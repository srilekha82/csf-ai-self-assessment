"""Run: .venv/bin/python -m unittest discover -s tests -v

The intake (numbers -> values), the shared options and the workbook writer. Everything is written to a temp dir."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ai_fixture  # noqa: E402,F401  (the frozen AI data: tests/fixtures/ai/)
import intake as IN  # noqa: E402
import config as OPT  # noqa: E402
from config import run_file  # noqa: E402
import write_questionnaire as WQ  # noqa: E402


def opt(*values, alone=()):
    return [{"value": v, "label": str(v), **({"alone": True} if v in alone else {})} for v in values]


# A small intake of the same shape as data/common/intake_options.json (menus spelled out, as config.py gives them),
# with its AI areas and area rules: the intake code is tested on these, not on today's menus.
MENUS = [
    {"key": "sector", "prompt": "Sector", "multi": False, "options": opt("finance", "healthcare")},
    {"key": "certs", "prompt": "Certs", "multi": True, "options": opt("none", "iso27001", "pci_dss", alone=("none",))},
    {"key": "ai_in_use", "prompt": "AI", "multi": False, "options": opt("none", "some", "unsure")},
    {"key": "role", "prompt": "Role", "multi": False, "ask_if": {"ai_in_use": "some"},
     "options": opt("consumer", "producer", "both")},
    {"key": "built_on_existing_model", "prompt": "Built on", "multi": False, "ask_if": {"role": ["producer", "both"]},
     "options": opt(True, False)},
    {"key": "given_to_others", "prompt": "Given", "multi": False, "ask_if": {"role": ["producer", "both"]},
     "options": opt(True, False)},
    {"key": "ai_usage", "prompt": "Usage", "multi": True, "optional": True, "ask_if": {"ai_in_use": "some"},
     "options": opt("internal_process", "customer_facing")},
    {"key": "ai_components", "prompt": "Components", "multi": True, "optional": True, "ask_if": {"ai_in_use": "some"},
     "options": opt("agent", "hosting")},
]
AREA_ORDER = ["internal_process", "customer_facing", "invisible_usage", "input", "output", "model", "agent", "mcp_tools",
              "hosting"]
AREA_RULES = {"always": ["invisible_usage"], "any_ai": ["input", "output"],
              "role": {"producer": ["model"], "both": ["model"]}, "with": {"agent": ["mcp_tools"]}}


def use_fixture_menus(test: unittest.TestCase, tmp: Path) -> None:
    """Point intake.py at the menus, areas and area rules above for this test."""
    (tmp / "areas.json").write_text(json.dumps({"ai_areas": [{"id": a} for a in AREA_ORDER]}))
    (tmp / "rules.json").write_text(json.dumps({"ai_area_rules": AREA_RULES}))
    for name, value in (("INTAKE_QUESTIONS", MENUS), ("BY_KEY", {q["key"]: q for q in MENUS}),
                        ("AI_AREAS", tmp / "areas.json"), ("AI_SCOPE_RULES", tmp / "rules.json")):
        test.addCleanup(setattr, IN, name, getattr(IN, name))
        setattr(IN, name, value)


def args(**over):
    base = dict(replace=False, org="Acme Corp", sector="1", certs="2 3", ai_in_use="2", role="1",
                built_on_existing_model=None, given_to_others=None, ai_usage="1 2", ai_components="1", date="2026-10-14", runs_dir=None)
    base.update(over)
    return type("A", (), base)()




class Intake(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        use_fixture_menus(self, self.tmp)

    def go(self, **over):
        a = args(runs_dir=str(self.tmp), **over)
        try:
            IN.write(a)
            return 0
        except SystemExit as e:
            return e.code

    def run_dir(self):
        return self.tmp / "Acme_Corp_2026-10-14"

    def usage(self):
        return json.loads(run_file(self.run_dir(), "ai_intake").read_text())

    def test_numbers_become_the_csf_and_ai_answers(self):
        self.assertEqual(self.go(), 0)
        intake = json.loads(run_file(self.run_dir(), "csf_intake").read_text())
        self.assertEqual((intake["sector"], intake["certs"]), ("finance", ["iso27001", "pci_dss"]))
        usage = self.usage()
        self.assertEqual(usage["ai_areas"], ["internal_process", "customer_facing", "invisible_usage", "input", "output",
                                             "agent", "mcp_tools"])
        self.assertEqual((usage["role"], usage["producer"]), ("consumer", None))
        self.assertEqual(set(usage), {"ai_in_use", "role", "producer", "ai_areas", "ai_energy"})

    def test_no_ai_keeps_only_invisible_usage(self):
        self.assertEqual(self.go(ai_in_use="1", role=None, ai_usage=None, ai_components=None, certs="3"), 0)
        usage = self.usage()
        self.assertEqual(usage["ai_areas"], ["invisible_usage"])
        self.assertEqual((usage["role"], usage["producer"]), (None, None))

    def test_producer_and_agents_bring_their_areas(self):
        # build, built on an existing model, not given to others; agents and a hosted model
        self.assertEqual(self.go(role="2", built_on_existing_model="1", given_to_others="2", ai_usage="", ai_components="1 2"), 0)
        usage = self.usage()
        for area in ("model", "agent", "mcp_tools", "hosting"):
            self.assertIn(area, usage["ai_areas"])
        self.assertEqual(usage["producer"], {"built_on_existing_model": True, "given_to_others": False})
        self.assertEqual(usage["role"], "producer")

    def test_both_keeps_the_usage_areas_and_adds_the_producer_ones(self):
        self.assertEqual(self.go(role="3", built_on_existing_model="2", given_to_others="1"), 0)
        usage = self.usage()
        self.assertEqual(usage["role"], "both")
        self.assertTrue({"internal_process", "customer_facing", "model"} <= set(usage["ai_areas"]))
        self.assertEqual(usage["producer"], {"built_on_existing_model": False, "given_to_others": True})

    def test_blank_menus_are_allowed(self):
        self.assertEqual(self.go(ai_usage="", ai_components=""), 0)
        usage = self.usage()
        self.assertEqual(usage["ai_areas"], ["invisible_usage", "input", "output"])
        self.assertEqual(usage["role"], "consumer")

    def test_bad_input_is_rejected_and_writes_nothing(self):
        for bad in (dict(sector="9"), dict(sector="x"), dict(sector="1 2"), dict(certs="1 2"), dict(certs=""),
                    dict(ai_usage="9"), dict(ai_components="1 7"), dict(role=None), dict(role="4"),
                    dict(built_on_existing_model="1"),                        # producer follow-up for a consumer
                    dict(role="2", built_on_existing_model=None, given_to_others="2"),  # follow-up missing for a producer
                    dict(ai_in_use="1"),                                      # questions answered without "some"
                    dict(ai_in_use="3", role=None, ai_usage=None, ai_components="1"),
                    dict(org="!!!"), dict(date="2026-13-01")):
            self.assertEqual(self.go(**bad), 1, bad)
            self.assertFalse(self.run_dir().exists(), bad)

    def test_an_existing_intake_is_not_overwritten_without_replace(self):
        self.assertEqual(self.go(), 0)
        self.assertEqual(self.go(sector="2"), 1)
        self.assertEqual(json.loads(run_file(self.run_dir(), "csf_intake").read_text())["sector"], "finance")
        self.assertEqual(self.go(sector="2", replace=True), 0)
        self.assertEqual(json.loads(run_file(self.run_dir(), "csf_intake").read_text())["sector"], "healthcare")

    def test_replace_moves_every_later_file_aside(self):
        self.assertEqual(self.go(), 0)
        run_dir = self.run_dir()
        for kind in ("csf_scope", "csf_rows", "filled_questionnaire", "csf_profile"):
            run_file(run_dir, kind).write_text("old")
        run_file(run_dir, "ai_questions_draft", bank="areas").write_text("old")
        (run_dir / "client_soa.xlsx").write_text("the client's own file")
        self.assertEqual(self.go(sector="2", replace=True), 0)
        moved = list(run_dir.glob("superseded_*"))
        self.assertEqual(len(moved), 1)
        self.assertEqual(len(list(moved[0].iterdir())), 5)
        self.assertFalse(run_file(run_dir, "csf_scope").exists())
        self.assertTrue((run_dir / "client_soa.xlsx").exists())                 # not ours: stays
        self.assertTrue(run_file(run_dir, "csf_intake").exists())

    def test_downstream_scripts_find_sector_and_certs(self):
        self.go()
        self.assertEqual(OPT.load_csf_intake(self.run_dir())["certs"], ["iso27001", "pci_dss"])
        with self.assertRaises(SystemExit):
            OPT.load_csf_intake(self.tmp / "missing")


class ScopeFromCertifications(unittest.TestCase):
    """The scope comes from the certifications held; the ISO 27001 SoA is not read in Stage 1 (it is Stage 2 evidence)."""

    def test_iso_related_subcategories_are_confirmatory_low_and_an_soa_changes_nothing(self):
        run = Path(tempfile.mkdtemp()) / "Acme_Corp_2026-10-14"
        run.mkdir()
        run_file(run, "csf_intake").write_text(json.dumps({"org": "Acme Corp", "date": "2026-10-14", "sector": "finance",
                                                         "certs": ["iso27001"]}))
        compute = lambda: __import__("subprocess").run(  # noqa: E731
            [sys.executable, str(ROOT / "scripts" / "compute_scope.py"), str(run)], capture_output=True, text=True)
        p = compute()
        self.assertEqual(p.returncode, 0, p.stderr)
        before = (run / "csf_scope.json").read_text()
        scope = {e["subcategory_id"]: e for e in json.loads(before)}
        self.assertEqual({e["state"] for e in scope.values()}, {"govern", "mapped"})       # ISO relates to every ID..RC
        self.assertEqual((scope["GV.OC-01"]["question_type"], scope["GV.OC-01"]["confidence"]), ("full_discovery", "high"))
        mapped = [e for e in scope.values() if e["state"] == "mapped"]
        self.assertTrue(mapped and all(e["question_type"] == "confirmatory" and e["confidence"] == "low"
                                       for e in mapped))
        self.assertFalse(any("note" in e for e in scope.values()))           # nothing for the client
        # an SoA left in the run folder is not read
        (run / "soa_parsed.json").write_text(json.dumps([
            {"control_id": "Annex A Controls: 5.9", "control_id_raw": "5.9", "applicable": False,
             "applicable_raw": "No", "exclusion_reason": "x", "implemented": None}]))
        self.assertEqual(compute().returncode, 0)
        self.assertEqual((run / "csf_scope.json").read_text(), before)
        # a sector bump marks the subcategory for a higher priority; it no longer changes what is asked
        self.assertTrue(scope["DE.CM-01"]["sector_bump"] and not scope["DE.CM-03"]["sector_bump"])
        self.assertFalse(any("bump" in e["reason"] for e in scope.values()))


class Metadata(unittest.TestCase):
    def test_a_refresh_updates_only_the_files_parsed(self):
        import parse_csf_source as PC
        from datetime import date
        path = Path(tempfile.mkdtemp()) / "metadata.json"
        old = {"last_refreshed": "2020-01-01", "is_placeholder": True, "record_count": None, "notes": "n"}
        path.write_text(json.dumps({"csf2_core.json": dict(old), "other.json": dict(old)}))
        PC.record_refresh(path, {"csf2_core.json": 106})
        doc = json.loads(path.read_text())
        self.assertEqual(doc["csf2_core.json"], {"last_refreshed": date.today().isoformat(), "is_placeholder": False,
                                                  "record_count": 106, "notes": "n"})
        self.assertEqual(doc["other.json"], old)
        self.assertIn("not recorded", PC.record_refresh(path.parent / "missing.json", {"x": 1}))


class CsetCsf2Set(unittest.TestCase):
    """CSET's own CSF 2.0 set (NCSF_V2) is replayed from the migrations and leads every subcategory in the bank."""
    SQL = [
        "INSERT INTO [dbo].[NEW_REQUIREMENT] ([Requirement_Id], [Requirement_Title], [Requirement_Text]) "
        "VALUES (10, N'ID.AM-01', N'Inventories of hardware are maintained')",
        "INSERT INTO [dbo].[NEW_REQUIREMENT] ([Requirement_Id], [Requirement_Title], [Requirement_Text]) "
        "VALUES (11, N'GV.OV-01', N'Outcomes are reviewed')",
        "INSERT INTO [dbo].[NEW_REQUIREMENT] ([Requirement_Id], [Requirement_Title], [Requirement_Text]) "
        "VALUES (12, N'ID.AM-1', N'CSF 1.1 numbering')",
        "INSERT INTO [dbo].[NEW_QUESTION] ([Question_Id], [Std_Ref], [Simple_Question]) "
        "VALUES (1, 'x', N'The organization maintains inventories of hardware (ID.AM-01).')",
        "INSERT INTO [dbo].[NEW_QUESTION] ([Question_Id], [Std_Ref], [Simple_Question]) VALUES (2, 'x', N'Old text?')",
        "INSERT INTO [dbo].[NEW_QUESTION] ([Question_Id], [Std_Ref], [Simple_Question]) VALUES (3, 'x', N'Gone?')",
        "UPDATE [dbo].[NEW_QUESTION] SET [Simple_Question]=N'Are outcomes reviewed (GV.OV-01)?' WHERE [Question_Id] = 2",
        "INSERT INTO [dbo].[REQUIREMENT_QUESTIONS_SETS] ([Question_Id], [Set_Name], [Requirement_Id]) "
        "VALUES (1, N'NCSF_V2', 12)",
        "UPDATE [dbo].[REQUIREMENT_QUESTIONS_SETS] SET [Requirement_Id]=10 WHERE [Question_Id] = 1 AND [Set_Name] = N'NCSF_V2'",
        "INSERT INTO [dbo].[REQUIREMENT_QUESTIONS_SETS] ([Question_Id], [Set_Name], [Requirement_Id]) "
        "VALUES (2, N'NCSF_V2', 11)",
        "INSERT INTO [dbo].[REQUIREMENT_QUESTIONS_SETS] ([Question_Id], [Set_Name], [Requirement_Id]) "
        "VALUES (3, N'NCSF_V2', 11)",
        "DELETE FROM [dbo].[REQUIREMENT_QUESTIONS_SETS] WHERE [Question_Id] = 3 AND [Set_Name] = N'NCSF_V2'",
        "INSERT INTO [dbo].[REQUIREMENT_QUESTIONS_SETS] ([Question_Id], [Set_Name], [Requirement_Id]) "
        "VALUES (3, N'NCSF_V1', 12)",
    ]

    def test_links_are_replayed_and_the_reference_suffix_dropped(self):
        import extract_cset_candidates as EX
        got = EX.extract_csf2_set(self.SQL)
        self.assertEqual(got, {
            "GV.OV-01": {"questions": [{"question_id": 2, "question_text": "Are outcomes reviewed?"}]},
            "ID.AM-01": {"questions": [{"question_id": 1, "question_text": "The organization maintains inventories of hardware."}]},
        })

    def test_the_csf2_question_leads_then_the_sets_for_the_sector(self):
        import build_csf_bank as BQ
        for name, value in (("SECTOR_BY_MODEL", {"ACET": "finance", "SSG IT": "saas_cloud"}),
                            ("REJECT_FLAGS", {"not_answerable", "empty_text", "truncated"}), ("STATEMENT_FIELD", "outcome")):
            self.addCleanup(setattr, BQ, name, getattr(BQ, name))
            setattr(BQ, name, value)                           # the test's own rules, not data/csf/bank_rules.json
        active = {s: {"subcategory_text": s} for s in ("GV.OV-01", "ID.AM-01", "RS.MA-02")}
        q = lambda text, model, flags=(), practice=None: {"question_text": text, "model_name": model, "flags": list(flags),
                                                         "practice": practice or {}}
        candidates = {"cset_commit": "c",
                      "questions": {"7": q("Are outcomes reviewed?", "ACET"),             # same wording as the CSF 2.0 one
                                    "8": q("Is the board told?", "ACET"),                 # finance only
                                    "9": q("", "SSG IT", ["statement_only"], {"outcome": "Development  environments\nare separated."}),
                                    "10": q("Is anything left?", "CPG2", ["not_answerable"]),
                                    "11": q("Is risk owned by someone?", "GENERIC")},     # no sector: every sector
                      "mappings": [{"qid": n, "subcategory_id": "GV.OV-01"} for n in (7, 8, 9, 10, 11)],
                      "csf2_set": {"GV.OV-01": {"questions": [{"question_id": 2, "question_text": "Are outcomes reviewed?"}]}}}
        ids = lambda sector: [c["cset_question_id"] for c in
                              BQ.build_bank(sector, candidates, active)["questions"]["GV.OV-01"]["candidates"]]
        self.assertEqual((ids("finance"), ids("saas_cloud"), ids("healthcare")), ([2, 8, 11], [2, 9, 11], [2, 11]))
        ssg = BQ.build_bank("saas_cloud", candidates, active)["questions"]["GV.OV-01"]["candidates"][1]
        self.assertEqual((ssg["question_text"], ssg["text_from"]), ("Development environments are separated.", "outcome"))
        self.assertEqual(BQ.build_bank("finance", candidates, active)["questions"]["ID.AM-01"]["candidates"], [])

class CsfBankCheck(unittest.TestCase):
    """build_csf_bank.py --check: a fresh build compared with the committed bank, the build date ignored."""

    def test_only_real_differences_are_reported(self):
        import build_csf_bank as BQ
        bank = {"sector": "finance", "cset_commit": "c", "built_on": "2026-11-01",
                "questions": {"GV.OV-01": {"candidates": [1]}, "ID.AM-01": {"candidates": []}}}
        fresh = dict(bank, built_on="2026-11-23")
        self.assertEqual(BQ.bank_differences("finance", fresh, bank), [])
        changed = dict(fresh, cset_commit="d", questions={"GV.OV-01": {"candidates": [2]}, "RS.MA-02": {"candidates": []}})
        self.assertEqual(BQ.bank_differences("finance", changed, bank),
                         ["finance: cset_commit 'c' -> 'd'", "finance GV.OV-01: questions differ",
                          "finance ID.AM-01: removed", "finance RS.MA-02: added"])
        self.assertEqual(BQ.bank_differences("finance", fresh, None), ["finance: no committed bank"])


class CsfEvidencePrompts(unittest.TestCase):
    def test_the_evidence_line_is_nists_examples_word_for_word(self):
        from pick_questions import csf_evidence_prompt
        frames = {"fallback_evidence": "fallback"}
        sub = {"implementation_examples": ["Ex1: Back up critical data", "Ex2: Test restores at least annually"]}
        self.assertEqual(csf_evidence_prompt(sub, frames), "Ex1: Back up critical data\nEx2: Test restores at least annually")
        self.assertEqual(csf_evidence_prompt({"implementation_examples": []}, frames), "fallback")


class Workbook(unittest.TestCase):
    def rows(self, function, sid, question, **extra):
        return [{"row_id": sid, "subcategories": [sid], "function": function, "label": "l", "question": question,
                 "bullets": ["b1", "b2"], "show": "ev", "impact": ["process"], "question_type": "full_discovery",
                 "confidence": "", "source": "s", "cis_reference": "", **extra}]

    def visible(self, wb):
        return [s.title for s in wb if s.sheet_state == "visible"]

    def write(self, framework, rows, out):
        sys.argv = ["x", str(rows), str(out)] + (["--framework", framework] if framework != "csf" else [])
        WQ.main()

    def test_either_sheet_can_be_rewritten_without_losing_the_other(self):
        import openpyxl
        tmp = Path(tempfile.mkdtemp())
        csf, ai, out = tmp / "csf.json", tmp / "ai.json", run_file(tmp, "questionnaire")
        csf.write_text(json.dumps(self.rows("GV", "GV.RM-01", "Is risk managed?")))
        ai.write_text(json.dumps(self.rows("GOVERN", "GOVERN 1.1", "Is AI governed?")))
        self.write("ai", ai, out)        # AI first
        self.write("csf", csf, out)      # then CSF: used to wipe the AI sheet
        self.write("csf", csf, out)      # and a CSF re-run must keep it
        wb = openpyxl.load_workbook(out)
        self.assertEqual(self.visible(wb), ["Read me", "CSF Questionnaire", "AI RMF Questionnaire",
                                            "External AI Questionnaire"])
        self.assertEqual(wb["AI RMF Questionnaire"].max_row, 3)          # instruction line, headers, one row
        self.assertEqual(wb["CSF Questionnaire"].max_row, 3)
        self.assertEqual(wb["Run"].sheet_state, "veryHidden")             # the run and banks used, for Stage 2

    def test_every_sheet_has_the_same_columns_and_a_bulleted_cover(self):
        import openpyxl
        tmp = Path(tempfile.mkdtemp())
        ext, out = tmp / "external.json", run_file(tmp, "questionnaire")
        rows = [*self.rows("DE", "DE.AE-02", "Are agents told apart?", label="Agents", threat="t DE"),
                *self.rows("PR", "PR.AA-05", "Are agent sign-ins limited?", label="Sign-ins", threat="t PR",
                           cis_reference="CIS 8.11")]
        ext.write_text(json.dumps(rows))
        self.write("external", ext, out)
        wb = openpyxl.load_workbook(out)
        ws = wb["External AI Questionnaire"]
        head = [c.value for c in ws[2]]                                   # row 1: the instruction line
        csf = [c.value for c in wb["CSF Questionnaire"][2]]
        self.assertEqual(head, [("AI threat" if h == "Category" else h) for h in csf])   # the CSF sheet's columns
        self.assertEqual(head[:13], ["Subcategory", "AI threat", "Question", "Cover in your answer", "Status",
                                     "How you do it (process)", "Suggested team", "Who does it (team)",
                                     "People impact (Yes/No)",
                                     "Data impact (Yes/No)", "Operations impact (Yes/No)",
                                     "Systems and assets impact (Yes/No)", "Evidence (document / record)"])
        self.assertTrue(all(ws.column_dimensions[c.column_letter].hidden for c in ws[2][13:]))   # the assessor's
        got = [{h: c.value for h, c in zip(head, r)} for r in ws.iter_rows(min_row=3)]
        self.assertEqual([r["Subcategory"] for r in got], ["PR.AA-05", "DE.AE-02"])   # CSF order
        self.assertEqual({k: got[0][k] for k in ("AI threat", "Cover in your answer", "Default impact", "CIS Reference",
                                                 "Status", "Who does it (team)", "Suggested team")},
                         {"AI threat": "Sign-ins", "Cover in your answer": "• b1\n• b2\nShow: ev",
                          "Default impact": "Operations", "CIS Reference": "CIS 8.11", "Status": None,
                          "Who does it (team)": None, "Suggested team": "IT, Security"})   # by CSF category (PR.AA)
        notes = {c.value for c in ws[2] if c.comment}
        self.assertTrue(set(head[:13]) <= notes)                          # every column explained in its header note
        readme = [r[0].value for r in wb["Read me"].iter_rows()]
        self.assertIn("External AI Questionnaire", readme)                # the Read me explains the sheets
        self.assertIn("Sign-ins", readme)                                 # and what each threat means
        lists = {str(dv.sqref).split(":")[0].rstrip("0123456789"): dv.formula1 for dv in ws.data_validations.dataValidation}
        self.assertEqual(lists["E"], '"' + ",".join(WQ.TEXT["status_values"]) + '"')

    def test_the_ai_system_inventory_sheet_shows_only_when_asked(self):
        import openpyxl
        from config import AI_QUESTION_RULES
        tmp = Path(tempfile.mkdtemp())
        ai, out = tmp / "ai.json", run_file(tmp, "questionnaire")
        ai.write_text(json.dumps(self.rows("GOVERN", "GOVERN 1.1", "Is AI governed?")))
        self.write("ai", ai, out)
        inv = json.loads(AI_QUESTION_RULES.read_text())["ai_system_inventory"]
        self.assertEqual(self.visible(openpyxl.load_workbook(out)), ["Read me", "CSF Questionnaire",
                                                                     "AI RMF Questionnaire",
                                                                     "External AI Questionnaire"])
        ai.write_text(json.dumps(self.rows("GOVERN", inv["subcategory"], "Do you keep a list of ...")))
        self.write("ai", ai, out)                                         # a re-run that asks it shows the sheet again
        wb = openpyxl.load_workbook(out)
        self.assertEqual(self.visible(wb), ["Read me", "CSF Questionnaire", "AI RMF Questionnaire",
                                            "External AI Questionnaire", inv["sheet"]])
        ws = wb[inv["sheet"]]
        header, example = [c.value for c in ws[2]], [c.value for c in ws[3]]
        self.assertTrue(example[0].startswith("Example"))                    # a worked example row, for the client
        self.assertEqual(example[header.index(list(inv["example"]["values"])[0])],
                         list(inv["example"]["values"].values())[0])
        hidden = [c.value for c in ws[2] if ws.column_dimensions[c.column_letter].hidden]
        self.assertEqual(hidden, [])                                      # no ai_intake_<org>.json: treated as unsure, all shown

    def area_columns_shown(self, usage):
        import openpyxl
        from config import AI_AREA_LABELS, AI_QUESTION_RULES
        tmp = Path(tempfile.mkdtemp())
        run_file(tmp, "ai_intake").write_text(json.dumps(usage))
        inv = json.loads(AI_QUESTION_RULES.read_text())["ai_system_inventory"]
        ai, out = tmp / "ai.json", run_file(tmp, "questionnaire")
        ai.write_text(json.dumps(self.rows("GOVERN", inv["subcategory"], "Do you keep a list of ...")))
        self.write("ai", ai, out)
        ws = openpyxl.load_workbook(out)[inv["sheet"]]
        labels = json.loads(AI_AREA_LABELS.read_text())["labels"]
        return {c.value for c in ws[2] if c.value in labels.values() and not ws.column_dimensions[c.column_letter].hidden}

    def test_the_ai_systems_sheet_shows_only_the_clients_ai_areas(self):
        from config import AI_AREA_LABELS
        labels = json.loads(AI_AREA_LABELS.read_text())["labels"]
        some = {"ai_in_use": "some", "ai_areas": ["customer_facing", "invisible_usage"]}
        self.assertEqual(self.area_columns_shown(some), {labels["customer_facing"], labels["invisible_usage"]})
        self.assertEqual(self.area_columns_shown({"ai_in_use": "unsure", "ai_areas": ["invisible_usage"]}),
                         set(labels.values()))                            # unsure: all, to find out what AI it has


if __name__ == "__main__":
    unittest.main()


class SuggestedTeam(unittest.TestCase):
    """The Suggested team column: by CSF category, by AI RMF category (first subcategory of a joined row), and for a
    client that does not build AI, Data science shown as IT."""

    def test_by_category_and_role(self):
        import write_questionnaire as WQ
        self.assertEqual(WQ.suggested_team("csf", {"row_id": "RS.CO-02", "subcategories": ["RS.CO-02"]}, False),
                         "Communications, Legal and compliance")
        self.assertEqual(WQ.suggested_team("external", {"row_id": "PR.DS-01"}, False), "Security, IT")
        joined = {"row_id": "MAP 5.1 + 3.2", "subcategories": ["MAP 5.1", "MAP 3.2"]}
        self.assertEqual(WQ.suggested_team("ai", joined, True), "Risk, Product")
        m2 = {"row_id": "MEASURE 2.7", "subcategories": ["MEASURE 2.7"]}
        self.assertEqual(WQ.suggested_team("ai", m2, True), "Data science, Security")
        self.assertEqual(WQ.suggested_team("ai", m2, False), "IT, Security")
        self.assertEqual(WQ.suggested_team("csf", {"row_id": "XX.YY-01"}, False), "")
