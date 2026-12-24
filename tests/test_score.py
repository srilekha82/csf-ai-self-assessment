"""Run: .venv/bin/python -m unittest discover -s tests -v

score.py on the sample run (tests/fixtures/sample_run/): drafts, then --accept, must equal expected/*.xlsx cell for
cell (values and fills), and expected/profile_data.json, score_note.md and priority_scored.json as they are; and each
row's priority and target must equal the ones worked out by hand from the scoring design (SAMPLE_PRIORITIES). Then small cases the sample does not cover, on a copy of it changed in the test: a level 4
lowered, a finance client with PCI DSS, an AI RMF row and an External AI row not applicable, a prompt above an answer,
an example AI usage, a workbook from another run or with a blank Status, an intake from an older version, the refusal
without the filled workbook, a rerun that replaces only the drafts; the AI usage sheet; priority.py's rules one by one;
and prefill.py saving what it wrote (prefill_cells.json). score.py and priority.py read the frozen rule
files (tests/fixtures/rules/, tests/frozen_rules.py); run folders are copied to a temp dir."""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import config  # noqa: E402
import priority  # noqa: E402
import score  # noqa: E402

SAMPLE = ROOT / "tests" / "fixtures" / "sample_run"
RUN = "Sample_2026-12-09"
CSF_FINAL, AI_FINAL = "csf_profile_Sample_self_rated.xlsx", "ai_rmf_profile_Sample_self_rated.xlsx"
CSF_DRAFT, AI_DRAFT = "csf_profile_Sample_self_rated_draft.xlsx", "ai_rmf_profile_Sample_self_rated_draft.xlsx"
CSF_SHEET, AI_SHEET = "Current and Target Profile", "AI RMF Profile"
NOTE, WHO, EVIDENCE = "Note", "Who does it (team)", "Evidence (document IDs)"
DONE_BY, HOW_OFTEN, WHAT = "Done by", "How often", "What you do"
S = {int(v[0]) if v[0].isdigit() else v: v for v in score.QUESTIONNAIRE_LAYOUT["status_values"]}


# The sample (healthcare, regulated data, recovery a week or more, customers could be harmed, ISO 27001; two vendor AI
# usages): worst case data 3, operations 2, people 3, assets 2; the governance rule holds (healthcare); on AI RMF rows
# the usages limit people to 3, data to 3, operations to 2, assets to 2. The same condition sets the minimum target:
# Medium and higher CSF outcomes aim for at least 3 (AI RMF rows keep their target from priority). Worked out by
# hand from the design:
SAMPLE_PRIORITIES = {
    "GV.PO-01": ("Medium", 3),    # through other controls, governance rule: with another failure; inside: at most 2
    "GV.SC-01": ("Medium", 3),    # the same; a quick line rated with its category (GV.SC)
    "GV.SC-02": ("Medium", 3),    # the same; a quick line marked higher, with its own answer
    "GV.SC-10": ("Medium", 3),    # the same (not applicable, still scored)
    "ID.RA-03": ("Medium", 3),    # with another failure; inside
    "PR.AA-05": ("High", 3),      # harm by itself; irreversible; data 3
    "PR.DS-11": ("High", 3),      # harm by itself; irreversible; data 3 (operations 2)
    "RC.RP-01": ("High", 3),      # harm by itself; outside; data 3
    "GOVERN 1.3": ("Medium", 2),  # governance rule: with another failure; inside; no minimum target on AI RMF
    "GOVERN 4.2": ("Medium", 2),
    "MANAGE 3.1": ("High", 3),    # harm by itself (continues unseen); outside; data and people 3
}


def cells(path: Path) -> dict:
    """{(sheet, cell): (value, fill colour or None)} of every cell of a workbook."""
    out = {}
    for ws in openpyxl.load_workbook(path).worksheets:
        for row in ws.iter_rows():
            for c in row:
                fill = c.fill.fgColor.rgb if c.fill.fill_type else None
                out[(ws.title, c.coordinate)] = (c.value, fill if isinstance(fill, str) else None)
    return out


def run_score(*args) -> tuple[int, str]:
    """score.main in this process (so the frozen rules apply): (exit code, output)."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            score.main([str(a) for a in args])
    except SystemExit as e:
        return (e.code if isinstance(e.code, int) else 1), str(e.code)
    return 0, out.getvalue()


class SampleRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / RUN
        shutil.copytree(SAMPLE / RUN, self.run_dir)

    def test_the_sample_gives_the_expected_profiles_cell_for_cell(self):
        code, out = run_score(self.run_dir)
        self.assertEqual(code, 0, out)
        self.assertIn("CSF: 7 rows scored, 3 lowered, 1 level 4 for review, 1 not applicable", out)
        self.assertFalse((self.run_dir / CSF_FINAL).exists())        # only drafts until accepted
        code, out = run_score(self.run_dir, "--accept")
        self.assertEqual(code, 0, out)
        for name in (CSF_FINAL, AI_FINAL):
            got, want = cells(self.run_dir / name), cells(SAMPLE / "expected" / name)
            diff = [(k, got.get(k), want.get(k)) for k in sorted(set(got) | set(want))
                    if got.get(k, (None, None)) != want.get(k, (None, None))]
            self.assertEqual(diff, [], name)
        got = json.loads((self.run_dir / "profile_data.json").read_text(encoding="utf-8"))
        want = json.loads((SAMPLE / "expected" / "profile_data.json").read_text(encoding="utf-8"))
        self.assertEqual(set(got.pop("profiles")), set(want.pop("profiles")))   # their hashes change with every save
        self.assertEqual(got, want)
        self.assertEqual(list(self.run_dir.glob("*.tmp")), [])          # accepted through temporary names, none left
        for name in ("score_note.md", "priority_scored.json"):   # the other files scoring writes, whole
            self.assertEqual((self.run_dir / name).read_text(encoding="utf-8"),
                             (SAMPLE / "expected" / name).read_text(encoding="utf-8"), name)
        lines = {sid: d["priority"]["line"] for f in ("csf", "ai_rmf") for sid, d in got[f].items()}
        self.assertEqual(lines, {sid: f"{p}, target {t}" for sid, (p, t) in SAMPLE_PRIORITIES.items()})
        self.assertEqual(got["external"][0]["level"], 0)          # level 0: not done at all
        self.assertEqual((got["external"][0]["priority"], got["external"][0]["target"]), SAMPLE_PRIORITIES["ID.RA-03"])

    def test_why_an_outcome_matters_more_with_ai_reaches_the_report_and_changes_no_priority(self):
        rows = json.loads((self.run_dir / "csf_rows.json").read_text(encoding="utf-8"))
        next(r for r in rows if r["row_id"] == "ID.RA-03")["ai_matters_more"] = {"ID.RA-03": "Old lists miss them."}
        (self.run_dir / "csf_rows.json").write_text(json.dumps(rows), encoding="utf-8")
        code, out = run_score(self.run_dir)
        self.assertEqual(code, 0, out)
        got = json.loads((self.run_dir / "profile_data_draft.json").read_text(encoding="utf-8"))
        answer = next(e for e in got["external"] if e["subcategory"] == "ID.RA-03")
        self.assertEqual(answer["matters_more"], "Old lists miss them.")
        self.assertEqual((answer["priority"], answer["target"]), SAMPLE_PRIORITIES["ID.RA-03"])

    def test_accept_refused_once_the_answers_changed(self):
        self.assertEqual(run_score(self.run_dir)[0], 0)
        book = self.run_dir / "filled_questionnaire_Sample.xlsx"
        book.write_bytes(book.read_bytes() + b"changed")
        code, out = run_score(self.run_dir, "--accept")
        self.assertEqual(code, 1)
        self.assertIn("changed after the drafts were made", out)
        self.assertFalse((self.run_dir / CSF_FINAL).exists())

    def test_refused_without_the_filled_workbook(self):
        (self.run_dir / "filled_questionnaire_Sample.xlsx").unlink()
        code, out = run_score(self.run_dir)
        self.assertEqual(code, 1)
        self.assertIn("check the answers first", out)
        self.assertFalse(list(self.run_dir.glob("*profile*")))

    def test_accept_needs_the_drafts_and_a_rerun_replaces_only_the_drafts(self):
        code, out = run_score(self.run_dir, "--accept")
        self.assertEqual(code, 1)
        self.assertIn("score.py", out)
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertEqual(run_score(self.run_dir, "--accept")[0], 0)
        final = (self.run_dir / CSF_FINAL).read_bytes()
        self.edit("CSF Questionnaire", "RC.RP-01", {"Status": S[2], DONE_BY: "Staff by hand", HOW_OFTEN: "Yearly",
                                                    WHAT: "1", EVIDENCE: "D01, recovery plan v1"})   # a held policy
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertEqual((self.run_dir / CSF_FINAL).read_bytes(), final)
        self.assertEqual(self.profile(CSF_DRAFT, CSF_SHEET, "RC.RP-01", 6), 2)

    def test_another_runs_workbook_or_a_blank_status_is_refused(self):
        self.edit("CSF Questionnaire", "RC.RP-01", {"Status": None})
        code, out = run_score(self.run_dir)
        self.assertEqual((code, "1 rows" in out), (1, True))
        moved = self.run_dir.parent / "Sample_2026-12-10"
        shutil.copytree(SAMPLE / RUN, moved)
        code, out = run_score(moved)
        self.assertEqual(code, 1)
        self.assertIn("not this run's questionnaire", out)

    def test_an_intake_from_an_older_version_is_refused(self):
        path = self.run_dir / "csf_intake_Sample.json"
        old = json.loads(path.read_text())
        del old["people_harm"], old["physical_equipment"]
        path.write_text(json.dumps(old), encoding="utf-8")
        code, out = run_score(self.run_dir)
        self.assertEqual(code, 1)
        self.assertIn("no answer to people_harm, physical_equipment", out)
        self.assertFalse(list(self.run_dir.glob("*profile*")))

    # Small cases on a changed copy of the sample.
    def edit(self, sheet: str, rid: str, values: dict, book="filled_questionnaire_Sample.xlsx"):
        path = self.run_dir / book
        wb = openpyxl.load_workbook(path)
        ws = wb[sheet]
        cols = {c.value: c.column for c in ws[2] if c.value}
        n = next(n for n in range(3, ws.max_row + 1) if ws.cell(n, 1).value == rid)
        for header, value in values.items():
            ws.cell(n, cols[header]).value = value
        wb.save(path)

    def profile(self, name: str, sheet: str, sid: str, col: int, fill=False):
        ws = openpyxl.load_workbook(self.run_dir / name)[sheet]
        n = next(n for n in range(2, ws.max_row + 1) if ws.cell(n, 1).value == sid)
        c = ws.cell(n, col)
        return (c.value, c.fill.fgColor.rgb if c.fill.fill_type else None) if fill else c.value

    def intake(self, **changes):
        path = self.run_dir / "csf_intake_Sample.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}), encoding="utf-8")

    def test_a_level_4_with_no_evidence_is_lowered_not_marked_for_review(self):
        self.edit("CSF Questionnaire", "ID.RA-03", {EVIDENCE: None, WHO: None})
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertEqual(self.profile(CSF_DRAFT, CSF_SHEET, "ID.RA-03", 6, fill=True), (1, "00FBD38D"))
        self.assertIn("Level lowered from 4 to 1: no evidence, no record named, no owner named.",
                      self.profile(CSF_DRAFT, CSF_SHEET, "ID.RA-03", 18))

    def test_the_picked_answer_in_words_and_the_rationale_is_the_simple_line(self):
        self.edit("CSF Questionnaire", "RC.RP-01", {
            "Status": S[2], DONE_BY: "A tool automatically", HOW_OFTEN: "At every change or event", WHAT: "All",
            EVIDENCE: "D09, playbook on the wiki"})
        self.edit("Documents", "D09", {"Have it?": "Yes"})             # a blank Have it? would not count
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda col: self.profile(CSF_DRAFT, CSF_SHEET, "RC.RP-01", col)  # noqa: E731
        self.assertEqual((get(5), get(6), get(13)), ("High", 2, 3))
        self.assertTrue(get(8).startswith("A tool automatically, at every change or event. Done: "))
        self.assertEqual(get(7), "D09 Business continuity, disaster recovery and backup plan")   # written: policies
        self.assertEqual(get(11), "D09, playbook on the wiki")          # the text besides IDs, as written
        self.assertFalse(get(15).startswith("Not yet"))                 # All: no point left for the target
        self.assertTrue(get(4).startswith("If recovery is not carried out to a plan, your day-to-day work stays down"))
        self.assertEqual(get(18).splitlines()[:3], [
            "High, target 3", "Worst case: regulated data (3)",
            "This protection: lets harm continue, so counts as harm by itself; the harm reaches outside"])

    def test_a_blank_quick_line_takes_its_category_and_a_raised_one_shows_its_own(self):
        self.edit("CSF Questionnaire", "GV.SC-02", {EVIDENCE: None, DONE_BY: None})       # raised, nothing of its own
        self.edit("CSF Questionnaire", "GV.SC overall", {"Status": S[3]})                 # now the same as the line
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda sid, col: self.profile(CSF_DRAFT, CSF_SHEET, sid, col)  # noqa: E731
        # GV.SC-02 is no longer higher: it borrows Done by and Evidence (D07) from the category row; no record: 2
        self.assertEqual(get("GV.SC-02", 6), 2)
        self.assertIn("Level lowered from 3 to 2: no record named.", get("GV.SC-02", 18))
        self.assertEqual(get("GV.SC-01", 6), 2)                     # the category's 3, D07 only: no record either
        self.assertIn("Rated with its category (GV.SC)", get("GV.SC-01", 18))
        self.edit("CSF Questionnaire", "GV.SC overall", {"Status": S[1]})                 # GV.SC-02 raised again
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertEqual(get("GV.SC-02", 6), 1)                     # its own cells only: no process, no document
        self.assertEqual(get("GV.SC-01", 6), 1)

    def test_finance_regulated_data_and_pci_dss_held(self):
        self.intake(sector="finance", certs=["iso27001", "pci_dss"])
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda sid, col: self.profile(CSF_DRAFT, CSF_SHEET, sid, col)  # noqa: E731
        self.assertEqual(get("PR.DS-11", 5), "High")             # no sector weighting: the answers decide
        self.assertIn("Also: Financial, regulated data, ISO 27001, PCI DSS, so this governance outcome counts as with "
                      "another failure", get("GV.PO-01", 18))
        self.assertEqual(get("PR.DS-11", 17).splitlines(),
                         ["ISO 27001: A.8.13", "PCI DSS: 9.3.1.1, 9.4.1.1, 9.4.1.2, 9.4.7, 12.10.1"])

    def test_not_applicable_ai_and_external_rows_and_an_example_usage(self):
        self.edit("AI RMF Questionnaire", "MANAGE 3.1", {"Status": S["Not applicable"], NOTE: "No vendor AI any more"})
        self.edit("External AI Questionnaire", "ID.RA-03", {"Status": S["Not applicable"], NOTE: "Covered by group"})
        self.edit("AI usage", "Patient triage chatbot (vendor) - suggests urgency from patients' answers",
                  {"AI usage (name and what it is used for)": "Example: triage chatbot"})
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda sid, col: self.profile(AI_DRAFT, AI_SHEET, sid, col)  # noqa: E731
        self.assertEqual([get("MANAGE 3.1", c) for c in range(3, 13)],
                         ["No", "No vendor AI any more"] + [None] * 8)
        # Without the triage chatbot, invoice scanning alone limits the AI RMF worst case: people 1, data 2,
        # operations 2, assets 2; GOVERN (with another failure, governance rule) drops to Low.
        self.assertEqual(get("GOVERN 1.3", 5), "Low")
        self.assertEqual(self.profile(CSF_DRAFT, CSF_SHEET, "ID.RA-03", 19),
                         "External AI (New AI threats not assessed): not applicable.")

    def test_a_row_left_off_the_sheet_is_named_by_its_outcomes(self):
        path = self.run_dir / "filled_questionnaire_Sample.xlsx"
        wb = openpyxl.load_workbook(path)
        ws = wb["AI RMF Questionnaire"]
        ws.delete_rows(next(n for n in range(3, ws.max_row + 1) if ws.cell(n, 1).value == "GOVERN 1.3 + 4.2"))
        wb.save(path)
        self.assertEqual(run_score(self.run_dir)[0], 0)
        note = (self.run_dir / "score_note.md").read_text(encoding="utf-8")
        self.assertIn("- Left out (not on the filled sheet, the rows file or the profile template): GOVERN 1.3, "
                      "GOVERN 4.2", note)

    def test_no_role_asked_leaves_the_applicability_layer_blank(self):
        path = self.run_dir / "ai_intake_Sample.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "ai_in_use": "unsure", "role": None}), encoding="utf-8")
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertIsNone(self.profile(AI_DRAFT, AI_SHEET, "MANAGE 3.1", 6))


class AIUsageSheet(unittest.TestCase):
    """The AI usage sheet: it limits the AI RMF worst case per impact to the highest across the usages (never above
    the intake's), the Notes and profile data name the usages that set the limit, and no usage listed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / RUN
        shutil.copytree(SAMPLE / RUN, self.run_dir)
        self.inv = config.ai_usage_sheet(config.AI_USAGE_RULES)

    def usages(self, *rows):
        """Replace the AI usage sheet's rows with these ({column: value})."""
        book = self.run_dir / "filled_questionnaire_Sample.xlsx"
        wb = openpyxl.load_workbook(book)
        ws = wb[self.inv["sheet"]]
        heads = {c.value: c.column for c in ws[2] if c.value}
        for n in range(3, ws.max_row + 1):
            for c in heads.values():
                ws.cell(n, c).value = None
        for n, row in enumerate(rows, start=3):
            for h, v in row.items():
                ws.cell(n, heads[h]).value = v
        wb.save(book)

    def usage(self, name, area, **answers):
        lowest = {h: v[0] for h, v in self.inv["criticality"].items()}
        return {self.inv["usage_column"]: name, self.inv["area_column"]: self.inv["areas"][area],
                self.inv["assets_column"]: "No", **lowest, **answers}

    def notes(self, sid):
        ws = openpyxl.load_workbook(self.run_dir / AI_DRAFT)[AI_SHEET]
        n = next(n for n in range(2, ws.max_row + 1) if ws.cell(n, 1).value == sid)
        return ws.cell(n, 12).value, ws.cell(n, 5).value

    def test_the_notes_name_the_usages_that_set_the_limit(self):
        regulated = "Confidential or regulated - reaches outsiders (must report)"
        self.usages(self.usage("Chargeback agent - drafts responses", "internal_process",
                               **{"People impact": "Customers or the public affected"}),
                    self.usage("Copilot", "vendor_ai", **{"Data impact": regulated}))
        self.assertEqual(run_score(self.run_dir)[0], 0)
        notes, prio = self.notes("MANAGE 3.1")
        self.assertEqual(prio, "High")
        self.assertIn("Your AI usage: data at most 3, from Copilot", notes)
        self.assertIn("Your AI usage: people at most 3, from Chargeback agent - drafts responses", notes)
        data = json.loads((self.run_dir / "profile_data_draft.json").read_text(encoding="utf-8"))
        usage = next(u for u in data["ai_rmf"]["MANAGE 3.1"]["priority"]["systems"] if u["name"] == "Copilot")
        self.assertEqual((usage["area"], usage["reason"]), ("AI inside products you buy", f"Data impact: {regulated}"))
        self.assertIn("threat", usage)                   # the area's AI threat, for the report's window
        self.assertEqual(data["ai_usage"], {"listed": 2})

    def test_a_usage_lowers_the_worst_case_and_never_raises_it(self):
        self.usages(self.usage("Spell checker", "internal_process"))
        self.assertEqual(run_score(self.run_dir)[0], 0)
        notes, prio = self.notes("MANAGE 3.1")
        self.assertEqual(prio, "Low")                    # every answer at its lowest: 1
        self.assertIn("Your AI usage: data at most 1, from Spell checker", notes)
        self.usages(self.usage("Dosing assistant", "customer_facing", **{"People impact": "Serious harm or loss of life"}))
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertEqual(self.notes("MANAGE 3.1")[1], "High")   # people 4 from the usage, but 3 from the intake

    def test_no_usage_listed_keeps_the_intakes_worst_case(self):
        self.usages()
        self.assertEqual(run_score(self.run_dir)[0], 0)
        notes, prio = self.notes("MANAGE 3.1")
        self.assertEqual(prio, "High")
        self.assertNotIn("Your AI usage", notes)
        self.assertEqual(json.loads((self.run_dir / "profile_data_draft.json").read_text(encoding="utf-8"))["ai_usage"], {"listed": 0})
        self.assertIn("No AI usage was listed", (self.run_dir / "score_note.md").read_text(encoding="utf-8"))

    def test_the_inventory_row_is_lowered_to_1_when_no_usage_is_listed(self):
        scored = {"na": False, "claimed": 3, "level": 3, "reasons": [], "review": False}
        self.assertEqual(score.no_inventory(scored, 1),
                         {"na": False, "claimed": 3, "level": 1, "reasons": ["no_usage_listed"], "review": False})
        at_one = {**scored, "claimed": 1, "level": 1}
        self.assertEqual(score.no_inventory(at_one, 1), at_one)

    def test_follow_up_lists_the_usage_sheets_gaps_without_stopping_scoring(self):
        import check_answers
        self.usages(self.usage("Copilot", "vendor_ai", **{"People impact": None}),
                    {self.inv["usage_column"]: "Mystery tool"})
        wb = openpyxl.load_workbook(self.run_dir / "filled_questionnaire_Sample.xlsx")
        got = check_answers.check_usage(wb, {"ai_in_use": "some",
                                             "ai_areas": ["vendor_ai", "invisible_usage", "customer_facing"]})
        self.assertEqual(got[0], "Areas you ticked in the intake with no AI usage listed: Customer-facing AI. "
                                 "List the usage in each, or check the intake.")
        # AI used without approval often cannot be listed: asked for, not a gap to fix
        self.assertEqual(got[1], "AI used without approval: list any you know of. It often cannot be listed, so an "
                                 "empty list here needs no fixing.")
        self.assertIn("Copilot: People impact left blank (it sets no limit on those impacts).", got)
        self.assertIn("Mystery tool: no Area picked.", got)
        self.assertEqual(check_answers.check_usage(wb, {"ai_in_use": "none"}), [])
        self.usages()
        wb = openpyxl.load_workbook(self.run_dir / "filled_questionnaire_Sample.xlsx")
        self.assertTrue(check_answers.check_usage(wb, {"ai_in_use": "some"})[0].startswith("No AI usage listed"))


class PriorityRules(unittest.TestCase):
    """priority.py, rule by rule, on made-up intakes (the frozen rules)."""

    BASE = {"sector": "consulting", "certs": [], "data_sensitivity": ["confidential"], "business_criticality": "days",
            "people_harm": "staff_only", "supplier_reliance": ["none"], "physical_equipment": False,
            "ai_in_use": "none"}

    def setUp(self):
        self.rules = priority.load()

    def client(self, usages=(), **answers):
        return priority.Client({**self.BASE, **answers}, list(usages), self.rules)

    def test_worst_case_per_impact_from_the_answers(self):
        c = self.client()
        self.assertEqual(c.worst, {"data": 3, "operations": 2, "people": 2, "assets": 2})
        c = self.client(data_sensitivity=["internal", "ip"], business_criticality="hours",
                        supplier_reliance=["essential_stops", "access_their_systems"], physical_equipment=True)
        self.assertEqual(c.worst, {"data": 4, "operations": 4, "people": 2, "assets": 4})   # 4 +1 +1, kept at 4
        c = self.client(supplier_reliance=["work_held_up", "access_their_systems"])
        self.assertEqual((c.worst["operations"], c.worst["assets"]), (3, 4))      # at least 3; operations' 3 +1

    def test_the_placeholder_comes_from_the_answer_that_set_the_level(self):
        self.assertEqual(self.client(business_criticality="hours").lines["operations"], "your customer service")
        c = self.client(business_criticality="hours", supplier_reliance=["essential_stops"])
        self.assertEqual(c.lines["operations"], "services other organisations depend on")
        c = self.client(business_criticality="minutes", supplier_reliance=["essential_stops"])
        self.assertEqual(c.lines["operations"], "services that lives or safety depend on")   # the earlier question
        c = self.client(business_criticality="days", supplier_reliance=["work_held_up"])      # no line: the next
        self.assertEqual(c.lines["operations"], "your day-to-day work")

    def test_directness_and_reach(self):
        c = self.client()
        self.assertEqual(c.outcome("PR.DS-01")["priority"], "High")       # harm by itself, data 3
        self.assertEqual(c.outcome("ID.AM-01")["priority"], "Medium")     # with another failure: 3 - 1
        self.assertEqual(c.outcome("GV.PO-01")["priority"], "Low")        # through other controls: 3 - 2
        c = self.client(data_sensitivity=["ip"])
        self.assertEqual(c.outcome("PR.DS-01")["priority"], "Critical")   # irreversible: no cap
        self.assertEqual(c.outcome("DE.CM-01")["priority"], "High")       # outside: at most 3
        self.assertEqual(c.outcome("ID.RA-01")["priority"], "Medium")     # inside: at most 2

    def test_an_exception_overrides_one_fact_and_says_why(self):
        o = self.client(business_criticality="minutes").outcome("PR.DS-11")   # backups add operations
        self.assertEqual(o["priority"], "Critical")
        self.assertIn("Unlike the rest of PR.DS: Without backups, systems cannot be brought back either", o["detail"])
        self.assertEqual(o["sources"]["directness"], "profile")

    def test_the_governance_rule_only_when_its_condition_holds(self):
        self.assertEqual(self.client().outcome("GV.PO-01")["priority"], "Low")
        o = self.client(sector="healthcare").outcome("GV.PO-01")
        self.assertEqual((o["priority"], o["sources"]["directness"]), ("Medium", "governance"))
        self.assertIn("Also: Healthcare, so this governance outcome counts as with another failure", o["detail"])
        o = self.client(supplier_reliance=["essential_stops"]).outcome("GOVERN 1.1")
        self.assertEqual(o["sources"]["directness"], "governance")
        self.assertEqual(self.client(sector="healthcare").outcome("ID.RA-01")["sources"]["directness"], "profile")

    def test_the_minimum_target_when_regulated_certified_or_essential(self):
        o = self.client().outcome("ID.RA-01")                        # with another failure, inside: Medium
        self.assertEqual((o["priority"], o["target"]), ("Medium", 2))
        self.assertFalse(any(x.startswith("Aims for") for x in o["detail"]))
        for intake in ({"sector": "healthcare"}, {"certs": ["iso27001"]}, {"supplier_reliance": ["essential_stops"]}):
            o = self.client(**intake).outcome("ID.RA-01")
            self.assertEqual((o["priority"], o["target"]), ("Medium", 3), intake)   # the priority does not move
            self.assertTrue(o["detail"][-1].startswith("Aims for at least level 3 (done with records) because: "))
            self.assertEqual(o["detail"][-1], o["plain"][-1])
        o = self.client(sector="healthcare", data_sensitivity=["public"]).outcome("ID.IM-01")
        self.assertEqual((o["priority"], o["target"]), ("Low", 1))      # Low keeps its target
        o = self.client(sector="healthcare").outcome("GOVERN 1.3")
        self.assertEqual((o["priority"], o["target"]), ("Medium", 2))   # AI RMF: no minimum target
        self.assertFalse(any(x.startswith("Aims for") for x in o["detail"]))
        o = self.client(sector="healthcare").outcome("PR.DS-01")
        self.assertEqual((o["priority"], o["target"]), ("High", 3))     # already 3 or more: no line
        self.assertFalse(any(x.startswith("Aims for") for x in o["detail"]))

    def test_the_reason_in_plain_words_says_when_the_cap_decided(self):
        o = self.client(data_sensitivity=["ip"]).outcome("ID.RA-01")   # 4 - 1 = 3, but inside: at most Medium
        self.assertEqual(o["priority"], "Medium")
        self.assertIn("This protection: harm needs one other failure too, so one level down; the harm stays inside",
                      o["detail"])
        self.assertIn("This protection: harm needs one other control to fail too, and the harm stays inside your "
                      "organisation", o["plain"])
        self.assertIn("The harm stays inside your organisation, so at most Medium", o["plain"])
        self.assertNotIn("The harm stays inside your organisation, so at most Medium", o["detail"])
        o = self.client().outcome("ID.RA-01")                           # 3 - 1 = 2: the worst case decided
        self.assertFalse(any("so at most" in x for x in o["plain"]))

    def test_exposure_rules_raise_or_only_explain(self):
        c = self.client(data_sensitivity=["ip"], ai_in_use="unsure")    # shadow AI: monitoring irreversible
        o = c.outcome("DE.CM-01")
        self.assertEqual((o["priority"], o["sources"]["reach"]), ("Critical", "shadow_ai"))
        self.assertIn(("shadow_ai", True), o["entries"])
        self.assertTrue(o["detail"][-1].endswith("(this raises it to Critical)"))
        o = c.outcome("ID.AM-02")                                        # reason only
        self.assertEqual(o["entries"], [("shadow_ai", False)])
        self.assertTrue(o["detail"][-1].endswith("(this does not change the priority here)"))
        o = self.client(ai_in_use="unsure").outcome("PR.AT-01")          # reason only, already at its worst case
        self.assertTrue(o["detail"][-1].endswith("(already at your worst case, so this keeps it at the top)"))

    def test_ai_that_holds_data_is_ip_on_its_protections_only(self):
        c = self.client(ai_in_use="some", ai_components=["source_data"])
        o = c.outcome("PR.DS-01")
        self.assertEqual((o["priority"], o["sources"]["worst_case"]), ("Critical", {"data": "ai_holds_ip"}))
        self.assertEqual(c.outcome("PR.DS-11")["priority"], "High")      # not one of its protections
        self.assertEqual(c.outcome("PR.PS-01")["priority"], "High")      # data 4, but outside caps it at 3
        o = self.client(ai_in_use="some", ai_components=["hosting"]).outcome("PR.PS-01")
        self.assertEqual((o["priority"], o["sources"]["directness"], o["sources"]["reach"]),
                         ("Critical", "model_hosting", "model_hosting"))

    def test_usage_limits_take_the_highest_usage_and_assets_never_below_operations(self):
        inv = self.rules["sheet"]
        lowest = {h: v[0] for h, v in inv["criticality"].items()}
        u = lambda name, **a: {"name": name, "area": "internal_process", "answers": {**lowest, **a}}  # noqa: E731
        got = priority.usage_limits([u("A", **{"Operations impact": "Only a rebuild brings it back (the business stops)"}),
                                     u("B", **{"Data impact": "IP (trade secrets / designs / source code / your models)"})],
                                    self.rules)
        self.assertEqual({k: v[0] for k, v in got.items()}, {"people": 1, "data": 4, "operations": 4, "assets": 4})
        self.assertEqual([n for n, *_ in got["assets"][1]], ["A"])
        c = self.client([u("A")], ai_in_use="some", data_sensitivity=["ip"])
        self.assertEqual(c.ai_worst["data"], 1)
        self.assertEqual(c.outcome("PR.DS-01")["priority"], "Critical")  # CSF rows keep the intake's worst case
        self.assertEqual(c.outcome("MEASURE 2.4")["priority"], "Low")

    def test_a_blank_usage_answer_leaves_that_impact_unlimited_whatever_the_others_say(self):
        lowest = {h: v[0] for h, v in self.rules["sheet"]["criticality"].items()}
        u = lambda name, answers: {"name": name, "area": "internal_process", "answers": answers}  # noqa: E731
        without = lambda *columns: {h: v for h, v in lowest.items() if h not in columns}  # noqa: E731
        limits = lambda *usages: {k: v[0] for k, v in priority.usage_limits(list(usages), self.rules).items()}  # noqa: E731
        agent, chatbot = u("Customer agent", {}), u("Chatbot", lowest)
        for usages in ([agent, chatbot], [chatbot, agent]):              # in either order
            self.assertEqual(limits(*usages), {})
            alone, both = (self.client(x, ai_in_use="some", data_sensitivity=["ip"]) for x in ([agent], usages))
            self.assertEqual(both.ai_worst, both.worst)
            self.assertEqual(both.outcome("MEASURE 2.4")["level"], alone.outcome("MEASURE 2.4")["level"])
        self.assertEqual(limits(u("Agent", without("Data impact")), chatbot),
                         {"people": 1, "operations": 1, "assets": 1})    # only the blank impact is unlimited
        self.assertEqual(limits(u("Agent", {**lowest, "Data impact": "typed in"}), chatbot),
                         {"people": 1, "operations": 1, "assets": 1})    # a value not on the list is no answer
        self.assertEqual(limits(u("Agent", without("Operations impact")), chatbot),
                         {"people": 1, "data": 1})                       # assets is never below operations: not known


class PrefillCells(unittest.TestCase):
    """prefill.py saves what it wrote, by sheet, row and column, and adds to it on a rerun."""

    def test_prefill_saves_what_it_wrote(self):
        def script(name, *args):
            p = subprocess.run([sys.executable, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True,
                               text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            script("intake.py", "write", "--org", "Mini", "--sector", "1", "--certs", "2", "--data-sensitivity", "2",
                   "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--regulated-check", "1", "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-08",
                   "--runs-dir", tmp)
            run_dir = Path(tmp) / "Mini_2026-12-08"
            rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?",
                     "bullets": [], "show": ""} for r in ("PR.AA-05", "GV.OC-01")]
            (run_dir / "csf_rows.json").write_text(json.dumps(rows), encoding="utf-8")
            (run_dir / "priority_intake.json").write_text(json.dumps({"intake": {}, "outcomes": {
                r: {"priority": "High", "target": 3, "line": "why"} for r in ("PR.AA-05", "GV.OC-01")}}), encoding="utf-8")
            script("write_questionnaire.py", run_dir / "csf_rows.json", run_dir / "questionnaire_Mini.xlsx")
            (run_dir / "soa_parsed.json").write_text(json.dumps({"source": "soa.xlsx", "layout": "test", "controls": [
                {"control_id": "Annex A Controls: 5.15", "where": "test", "control_raw": "A.5.15", "applicable": True,
                 "applicable_raw": "Yes", "status": "Implemented", "status_raw": "Implemented", "reason": None,
                 "how": "Role-based access", "owner": "IT", "evidence": "Access standard"}]}), encoding="utf-8")
            script("prefill.py", run_dir)
            saved = json.loads((run_dir / "prefill_cells.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["CSF Questionnaire"]["PR.AA-05"], {
                NOTE: "A.5.15 (Implemented)", WHO: "IT", EVIDENCE: "Y01"})
            script("prefill.py", run_dir)                     # nothing new to write: what was saved stays
            self.assertEqual(json.loads((run_dir / "prefill_cells.json").read_text(encoding="utf-8")), saved)


if __name__ == "__main__":
    unittest.main()
