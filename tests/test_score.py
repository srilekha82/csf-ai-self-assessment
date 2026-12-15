"""Run: .venv/bin/python -m unittest discover -s tests -v

score.py on the sample run (tests/fixtures/sample_run/): drafts, then --accept, must equal expected/*.xlsx cell for
cell (values and fills). Then small cases the sample does not cover, on a copy of it changed in the test: a level 4
lowered, all impacts No, a finance client's key impact, PCI DSS held, an AI RMF row and an External AI row not
applicable, a prompt above an answer, an example AI system, a workbook from another run or with a blank Status, the
refusal without the filled workbook, a rerun that replaces only the drafts; and prefill.py saving what it wrote
(prefill_cells.json). score.py reads the frozen rules of tests/fixtures/sample_run/rules/ and the frozen AI mapping
(tests/fixtures/ai/); run folders are copied to a temp dir."""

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
import ai_fixture  # noqa: E402,F401  (the frozen AI mapping: tests/fixtures/ai/)
import ai_priority  # noqa: E402
import score  # noqa: E402

SAMPLE = ROOT / "tests" / "fixtures" / "sample_run"
RULES = SAMPLE / "rules"
AI = ai_fixture.FIXTURE  # the one frozen copy of the AI rules and labels
RUN = "Sample_2026-12-09"
CSF_FINAL, AI_FINAL = "csf_profile_Sample_self_rated.xlsx", "ai_rmf_profile_Sample_self_rated.xlsx"
CSF_DRAFT, AI_DRAFT = "csf_profile_Sample_self_rated_draft.xlsx", "ai_rmf_profile_Sample_self_rated_draft.xlsx"
CSF_SHEET, AI_SHEET = "Current and Target Profile", "AI RMF Profile"
HOW, WHO, EVIDENCE = "How you do it (process)", "Who does it (team)", "Evidence (document / record)"


def frozen():
    """Point score.py and ai_priority.py at the frozen rules."""
    score.SCORING_RULES, score.REPORT_STYLE = RULES / "scoring_rules.json", RULES / "report_style.json"
    score.AREA_LABELS, score.SYSTEMS_SHEET = AI / "area_client_labels.json", AI / "ai_systems_sheet.json"
    ai_priority.SCORING_RULES = RULES / "scoring_rules.json"
    ai_priority.AI_SYSTEMS_SHEET = AI / "ai_systems_sheet.json"
    score.DEPENDENCY_TREE = RULES / "dependencies.json"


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
        frozen()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / RUN
        shutil.copytree(SAMPLE / RUN, self.run_dir)

    def test_the_sample_gives_the_expected_profiles_cell_for_cell(self):
        code, out = run_score(self.run_dir)
        self.assertEqual(code, 0, out)
        self.assertIn("CSF: 5 rows scored, 3 lowered, 1 level 4 for review, 1 not applicable", out)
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
        note = (self.run_dir / "score_note.md").read_text(encoding="utf-8")
        self.assertIn("PR.DS-11: 2 to 1 (no process described)", note)
        self.assertIn("  - ID.RA-03", note)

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
        self.edit("CSF Questionnaire", "RC.RP-01", {"Status": "2 Written down", HOW: "Recovery plan v1"})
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
        self.assertEqual(self.profile(CSF_DRAFT, CSF_SHEET, "ID.RA-03", 6, fill=True), (2, "00FBD38D"))
        self.assertIn("Level lowered from 4 to 2: no evidence, no owner named.",
                      self.profile(CSF_DRAFT, CSF_SHEET, "ID.RA-03", 18))

    def test_impacts_all_no_give_medium_and_a_prompt_above_an_answer_is_dropped(self):
        self.edit("CSF Questionnaire", "RC.RP-01", {
            "Status": "2 Written down", HOW: "In brief: how this supports your recovery.\nPlaybook followed",
            **{f"{n} impact (Yes/No)": "No" for n in ("People", "Data", "Operations", "Systems and assets")}})
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda col: self.profile(CSF_DRAFT, CSF_SHEET, "RC.RP-01", col)  # noqa: E731
        self.assertEqual((get(5), get(6), get(7), get(13)), ("Medium", 2, "Playbook followed", 3))
        self.assertEqual(get(18), "Priority Medium (no impact); target 3.")

    def test_finance_regulated_data_and_pci_dss_held(self):
        self.intake(sector="finance", certs=["iso27001", "pci_dss"])
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda sid, col: self.profile(CSF_DRAFT, CSF_SHEET, sid, col)  # noqa: E731
        self.assertEqual(get("PR.DS-11", 5), "High")             # no sector raise: a fine is bearable
        self.assertEqual(get("PR.DS-11", 18).splitlines()[0],
                         "Priority High (data impact, regulated data); target 3.")
        self.assertEqual(get("PR.DS-11", 17).splitlines(),
                         ["ISO 27001: A.8.13", "PCI DSS: 9.3.1.1, 9.4.1.1, 9.4.1.2, 9.4.7, 12.10.1"])

    def test_not_applicable_ai_and_external_rows_and_an_example_system(self):
        self.edit("AI RMF Questionnaire", "MANAGE 3.1", {"Status": "Not applicable", HOW: "No vendor AI any more"})
        self.edit("External AI Questionnaire", "ID.RA-03", {"Status": "Not applicable", HOW: "Covered by group"})
        self.edit("AI systems", "Patient triage chatbot (vendor): suggests urgency from symptoms",
                  {"AI system (name and what it is used for)": "Example: triage chatbot"})
        self.assertEqual(run_score(self.run_dir)[0], 0)
        get = lambda sid, col: self.profile(AI_DRAFT, AI_SHEET, sid, col)  # noqa: E731
        self.assertEqual([get("MANAGE 3.1", c) for c in range(3, 13)],
                         ["No", "No vendor AI any more"] + [None] * 8)
        # Without the triage chatbot, the organisation's highest system is invoice scanning (Medium); the row's
        # own impacts (systems and assets, recovery a week or more) are Low.
        self.assertEqual(get("GOVERN 1.3", 5), "Medium")
        self.assertEqual(self.profile(CSF_DRAFT, CSF_SHEET, "ID.RA-03", 19),
                         "External AI (New AI threats not assessed): not applicable.")

    def test_no_role_asked_leaves_the_applicability_layer_blank(self):
        path = self.run_dir / "ai_intake_Sample.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "ai_in_use": "unsure", "role": None}), encoding="utf-8")
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertIsNone(self.profile(AI_DRAFT, AI_SHEET, "MANAGE 3.1", 6))


class AIUsageSheet(unittest.TestCase):
    """The AI usage sheet (decided by the user 2026-12-14 and 15): a usage's level and the answers that set it in the
    Notes and profile data, GOVERN borrowed through the dependency tree, and no usage listed."""

    def setUp(self):
        frozen()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run_dir = Path(tmp.name) / RUN
        shutil.copytree(SAMPLE / RUN, self.run_dir)
        self.inv = json.loads((AI / "ai_systems_sheet.json").read_text(encoding="utf-8"))

    def usages(self, *rows):
        """Replace the workbook's legacy AI systems sheet with an AI usage sheet holding these rows ({column: value})."""
        book = self.run_dir / "filled_questionnaire_Sample.xlsx"
        wb = openpyxl.load_workbook(book)
        for old in (self.inv["legacy"]["sheet"], self.inv["sheet"]):
            if old in wb.sheetnames:
                del wb[old]
        ws = wb.create_sheet(self.inv["sheet"])
        heads = [self.inv["usage_column"], self.inv["area_column"], self.inv["assets_column"], *self.inv["criticality"]]
        for i, h in enumerate(heads, start=1):
            ws.cell(2, i, h)
        for n, row in enumerate(rows, start=3):
            for i, h in enumerate(heads, start=1):
                ws.cell(n, i, row.get(h))
        wb.save(book)

    def usage(self, name, area, **answers):
        lowest = {h: v[0] for h, v in self.inv["criticality"].items()}
        return {self.inv["usage_column"]: name, self.inv["area_column"]: self.inv["areas"][area],
                self.inv["assets_column"]: "No", **lowest, **answers}

    def notes(self, sid):
        ws = openpyxl.load_workbook(self.run_dir / AI_DRAFT)[AI_SHEET]
        n = next(n for n in range(2, ws.max_row + 1) if ws.cell(n, 1).value == sid)
        return ws.cell(n, 12).value, ws.cell(n, 5).value

    def test_the_notes_name_the_usage_and_the_answer_that_set_its_level(self):
        changes = "Changes customer-facing or production systems"
        self.usages(self.usage("Chargeback agent - drafts responses", "internal_process",
                               **{"Legal or regulatory trouble": "A regulator could act or fine us"}),
                    self.usage("Copilot", "vendor_ai", **{"Systems and assets impact": changes}))
        self.assertEqual(run_score(self.run_dir)[0], 0)
        notes, priority = self.notes("MANAGE 3.1")      # third-party AI, systems impact: Copilot, not the agent
        self.assertEqual(priority, "High")
        self.assertIn(f"AI usage: Copilot (Systems and assets impact: {changes})", notes)
        self.assertNotIn("Chargeback", notes)
        data = json.loads((self.run_dir / "profile_data_draft.json").read_text(encoding="utf-8"))
        usage = data["ai_rmf"]["MANAGE 3.1"]["priority"]["systems"][0]
        self.assertEqual((usage["name"], usage["area"]), ("Copilot", "AI inside products you buy"))
        self.assertIn("threat", usage)                   # the area's AI threat, for the report's window
        self.assertEqual(data["ai_usage"], {"listed": 2})

    def test_govern_borrows_the_level_of_the_outcomes_it_supports(self):
        self.usages(self.usage("Copilot", "vendor_ai",
                               **{"Systems and assets impact": "Reads your systems or changes internal ones"}),
                    self.usage("Chargeback agent", "internal_process",
                               **{"People impact": "Serious harm or loss of life"}))
        self.assertEqual(run_score(self.run_dir)[0], 0)
        self.assertEqual(self.notes("MANAGE 3.1")[1], "Medium")
        notes, priority = self.notes("GOVERN 1.3")       # GOVERN runs in parallel with MANAGE in the frozen tree
        self.assertEqual(priority, "Medium")             # not the Critical usage
        self.assertEqual(notes.splitlines()[0], "Priority Medium (governance: supports MANAGE 3.1); target 3.")

    def test_no_usage_listed_keeps_each_rows_own_priority(self):
        self.usages()
        self.assertEqual(run_score(self.run_dir)[0], 0)
        notes, priority = self.notes("GOVERN 1.3")
        self.assertNotIn("AI usage", notes)              # its own impacts (systems and assets) only
        self.assertEqual(json.loads((self.run_dir / "profile_data_draft.json").read_text(encoding="utf-8"))["ai_usage"], {"listed": 0})
        self.assertIn("No AI usage was listed", (self.run_dir / "score_note.md").read_text(encoding="utf-8"))

    def test_the_inventory_row_is_lowered_to_1_when_no_usage_is_listed(self):
        scored = {"na": False, "claimed": 3, "level": 3, "reasons": [], "review": False}
        self.assertEqual(score.no_inventory(scored),
                         {"na": False, "claimed": 3, "level": 1, "reasons": ["no_usage_listed"], "review": False})
        at_one = {**scored, "claimed": 1, "level": 1}
        self.assertEqual(score.no_inventory(at_one), at_one)

    def test_follow_up_lists_the_usage_sheets_gaps_without_stopping_scoring(self):
        import check_answers
        self.usages(self.usage("Copilot", "vendor_ai", **{"Financial loss": None}),
                    {self.inv["usage_column"]: "Mystery tool"})
        wb = openpyxl.load_workbook(self.run_dir / "filled_questionnaire_Sample.xlsx")
        got = check_answers.check_usage(wb, {"ai_in_use": "some", "ai_areas": ["vendor_ai", "invisible_usage"]})
        self.assertEqual(got[0], "Areas you ticked in the intake with no AI usage listed: AI used without approval. "
                                 "List the usage in each, or check the intake.")
        self.assertIn("Copilot: Financial loss left blank (counted as Medium).", got)
        self.assertIn("Mystery tool: no Area picked.", got)
        self.assertEqual(check_answers.check_usage(wb, {"ai_in_use": "none"}), [])
        self.usages()
        wb = openpyxl.load_workbook(self.run_dir / "filled_questionnaire_Sample.xlsx")
        self.assertTrue(check_answers.check_usage(wb, {"ai_in_use": "some"})[0].startswith("No AI usage listed"))


class PriorityRules(unittest.TestCase):
    """Impact x severity (decided by the user 2026-12-15): a blank row takes its own impacts and its sector's; no sector raise;
    governance borrows through the dependency tree."""

    def setUp(self):
        frozen()
        self.rules = json.loads(score.SCORING_RULES.read_text(encoding="utf-8"))
        self.row = {"row_id": "PR.DS-11", "subcategories": ["PR.DS-11"], "impact": ["data"]}

    def priority(self, answer, **intake):
        base = {"sector": "finance", "data_sensitivity": "regulated", "business_criticality": "week_or_more"}
        return score.row_priority(self.row, answer, {**base, **intake}, self.rules)[:2]

    def test_a_blank_row_takes_its_own_impacts_and_its_sectors(self):
        self.assertEqual(self.priority({}), ("High", ["data impact, regulated data"]))   # its own: data
        self.assertEqual(self.priority({}, sector="healthcare")[0], "High")             # still its data impact
        self.row["impact"] = ["assets"]                                                 # + healthcare's people, ops
        self.assertEqual(self.priority({}, sector="healthcare")[0], "Medium")
        self.assertEqual(self.priority({}, sector="healthcare", business_criticality="hours"),
                         ("High", ["operations impact, recovery hours"]))

    def test_no_sector_raise_and_ip_is_critical(self):
        marked = {"Data impact (Yes/No)": "Yes", "People impact (Yes/No)": "No"}
        self.assertEqual(self.priority(marked)[0], "High")                 # regulated data: bearable
        self.assertEqual(self.priority(marked, data_sensitivity="ip"), ("Critical", ["data impact, IP data"]))

    def test_governance_blocks_at_the_highest_runs_in_parallel_at_the_most_common(self):
        link = lambda pre, dep, strength: {"framework": "csf", "prerequisite": pre, "dependant": dep,  # noqa: E731
                                           "kind": "dependency", "strength": strength}
        levels = {"PR.DS-01": "Medium", "PR.DS-02": "Medium", "RC.RP-01": "High", "DE.CM-01": "Low"}
        got = score.governance(levels, ["GV.RM-01", "GV.PO-01", "GV.OC-01"], "csf", self.rules,
                               [link("GV.RM", "RC.RP", "order"), link("GV.PO", "PR", "parallel"),
                                {**link("GV.OC", "RC", "order"), "kind": "feedback"}])
        self.assertEqual(got["GV.RM-01"], ("High", ["governance: comes before RC.RP-01"]))
        self.assertEqual(got["GV.PO-01"], ("Medium", ["governance: supports PR.DS-01, PR.DS-02"]))
        self.assertEqual(got["GV.OC-01"], ("Medium", ["governance: the level most outcomes have"]))   # feedback: no


class PrefillCells(unittest.TestCase):
    """prefill.py saves what it wrote, by sheet, row and column, and adds to it on a rerun."""

    def test_prefill_saves_what_it_wrote(self):
        def script(name, *args):
            p = subprocess.run([sys.executable, str(ROOT / "scripts" / name), *map(str, args)], capture_output=True,
                               text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            script("intake.py", "write", "--org", "Mini", "--sector", "1", "--certs", "2", "--data-sensitivity", "2",
                   "--business-criticality", "3", "--ai-in-use", "1", "--ai-energy", "3", "--date", "2026-12-08",
                   "--runs-dir", tmp)
            run_dir = Path(tmp) / "Mini_2026-12-08"
            rows = [{"row_id": r, "subcategories": [r], "function": r[:2], "label": "x", "question": "Q?",
                     "bullets": [], "show": ""} for r in ("PR.AA-05", "GV.OC-01")]
            (run_dir / "csf_rows.json").write_text(json.dumps(rows), encoding="utf-8")
            script("write_questionnaire.py", run_dir / "csf_rows.json", run_dir / "questionnaire_Mini.xlsx")
            (run_dir / "soa_parsed.json").write_text(json.dumps({"source": "soa.xlsx", "layout": "test", "controls": [
                {"control_id": "Annex A Controls: 5.15", "where": "test", "control_raw": "A.5.15", "applicable": True,
                 "applicable_raw": "Yes", "status": "Implemented", "status_raw": "Implemented", "reason": None,
                 "how": "Role-based access", "owner": "IT", "evidence": "Access standard"}]}), encoding="utf-8")
            script("prefill.py", run_dir)
            saved = json.loads((run_dir / "prefill_cells.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["CSF Questionnaire"]["PR.AA-05"], {
                HOW: "A.5.15 (Implemented)", WHO: "IT", EVIDENCE: "Access standard"})
            script("prefill.py", run_dir)                     # nothing new to write: what was saved stays
            self.assertEqual(json.loads((run_dir / "prefill_cells.json").read_text(encoding="utf-8")), saved)


if __name__ == "__main__":
    unittest.main()
