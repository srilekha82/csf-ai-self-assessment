"""
The dependency tree: dependencies.py (the checks, expansion, cycles) and record_dependencies.py (record, review sheet,
accept). Every file is written to a temp dir; the real tree and sheet are never touched.
"""

import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import config  # noqa: E402
import dependencies as D  # noqa: E402
import record_dependencies as R  # noqa: E402
import sheet_io  # noqa: E402

RULES = json.loads((ROOT / "tests/fixtures/sample_run/rules/roadmap_rules.json").read_text(encoding="utf-8"))["dependency_rules"]


def link(pre, dep, framework="csf", kind="dependency", strength="order", basis="own_judgement", **extra):
    out = {"framework": framework, "prerequisite": pre, "dependant": dep, "kind": kind, "strength": strength,
           "basis": basis, "source": "", "quote": "", "why": "a reason a reviewer can check"}
    out["level"] = D.link_level(out)
    return {**out, **extra}


class Checks(unittest.TestCase):
    def test_a_sound_tree_passes(self):
        links = [link("ID.AM", "PR"), link("RS.MA", "RC.RP"),
                 link("MAP", "MEASURE 1", "ai_rmf", basis="nist_stated", source="ai_rmf_outcome",
                      quote="enumerated during the Map function", why=""),
                 link("GOVERN", "MANAGE", "ai_rmf", strength="parallel", basis="nist_stated",
                      source="ai_rmf_profile_template", quote="as defined by the govern function", why=""),
                 link("GV", "ID", strength="parallel", basis="nist_stated", source="csf_2_0",
                      quote="informs how an organization will implement the other five Functions", why=""),
                 link("MAP", "MANAGE", "ai_rmf", basis="nist_stated", source="ai_rmf_1_0", why="",
                      quote="would start with the MAP function and continue to MEASURE or MANAGE")]
        self.assertEqual(D.check(links, RULES), [])

    def test_unknown_ids_and_a_level_that_does_not_match(self):
        problems = D.check([link("ID.ZZ", "PR"), link("MAP 9.9", "MANAGE", "ai_rmf"),
                            dict(link("ID.AM", "PR"), level="subcategory")], RULES)
        self.assertTrue(any("'ID.ZZ' is not a csf" in p for p in problems), problems)
        self.assertTrue(any("'MAP 9.9' is not a ai_rmf" in p for p in problems), problems)
        self.assertTrue(any("level is 'subcategory', the ids give 'function'" in p for p in problems), problems)

    def test_withdrawn_csf_ids_are_not_real(self):
        self.assertTrue(D.check([link("ID.AM-06", "PR.AA-01")], RULES))

    def test_a_bad_quote_a_missing_why_and_overlapping_sides(self):
        problems = D.check([link("MAP", "MEASURE 1", "ai_rmf", basis="nist_stated", source="ai_rmf_outcome",
                                 quote="words NIST never wrote"),
                            link("ID.AM", "PR", why=""), link("ID", "ID.AM-01")], RULES)
        self.assertTrue(any("quote not found" in p for p in problems), problems)
        self.assertTrue(any("needs a why" in p for p in problems), problems)
        self.assertTrue(any("overlap" in p for p in problems), problems)

    def test_a_cycle_is_found_after_expansion_but_a_feedback_link_never_closes_one(self):
        self.assertTrue(any("cycle" in p for p in D.check([link("ID", "PR"), link("PR.AA-01", "ID.AM-01")], RULES)))
        self.assertEqual(D.check([link("ID", "PR"), link("PR.AA-01", "ID.AM-01", kind="feedback")], RULES), [])

    def test_expand_covers_every_subcategory_under_each_side(self):
        pairs = D.expand([link("GV.OC", "GV.RM")], D.subcategories())
        self.assertEqual(len(pairs), 5 * 7)
        self.assertTrue(all(p.startswith("GV.OC-") and d.startswith("GV.RM-") for _, p, d in pairs))


class RecordAndAccept(unittest.TestCase):
    """record -> the review sheet -> your edits imported -> accept, all in a temp dir."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        t = Path(tmp.name)
        saved = {k: getattr(config, k) for k in ("DEPENDENCIES", "DEPENDENCIES_DRAFT", "DEPENDENCIES_XLSX",
                                                 "DEPENDENCY_BUILD", "DEPENDENCY_LOG", "DEPENDENCY_WORK",
                                                 "ROADMAP_RULES")}
        self.addCleanup(lambda: [setattr(config, k, v) for k, v in saved.items()])
        config.DEPENDENCIES, config.DEPENDENCIES_DRAFT = t / "dependencies.json", t / "authoring" / "draft.json"
        config.DEPENDENCIES_XLSX, config.DEPENDENCY_BUILD = t / "authoring" / "dependencies.xlsx", t / "build"
        config.DEPENDENCY_LOG, config.DEPENDENCY_WORK = t / "build" / "judgement_log", t / "build" / "work"
        config.ROADMAP_RULES = ROOT / "tests/fixtures/sample_run/rules/roadmap_rules.json"
        old_log = R.LOG
        R.LOG = t / "build" / "audit.jsonl"
        self.addCleanup(lambda: setattr(R, "LOG", old_log))
        config.DEPENDENCIES.write_text(json.dumps({"description": "test", "links": []}), encoding="utf-8")
        self.t = t

    def run_mode(self, *args) -> tuple[int, str]:
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                R.main([str(a) for a in args])
        except SystemExit as e:
            return (e.code if isinstance(e.code, int) else 1), out.getvalue() + str(e.code)
        return 0, out.getvalue()

    def write(self, name, doc) -> Path:
        path = self.t / name
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def sheet_rows(self):
        ws = openpyxl.load_workbook(config.DEPENDENCIES_XLSX)["Links"]
        rows = list(ws.iter_rows(values_only=True))
        return ws, rows[0], rows[1:]

    def test_record_flags_what_needs_a_person_and_accept_waits_for_pass(self):
        links = self.write("links.json", {"links": [
            link("ID.AM", "PR"), link("MAP 1.5", "MEASURE 2.6", "ai_rmf", strength="move"),
            link("ID.RA", "DE.AE")]})
        evaluation = self.write("eval.json", {"verdicts": [
            {"prerequisite": "ID.RA", "dependant": "DE.AE", "kind": "dependency", "verdict": "fail",
             "reason": "too broad"}], "missing": [link("RS.MA", "RC.RP")]})
        code, out = self.run_mode("record", "csf", links, "--evaluation", evaluation, "--model", "test-model")
        self.assertNotEqual(code, 0, out)                                      # an ai_rmf link in a csf file
        self.assertFalse(config.DEPENDENCY_LOG.exists())                       # rejected whole: nothing recorded
        links = self.write("links.json", {"links": [link("ID.AM", "PR"), link("ID.RA", "DE.AE"),
                                                    link("GV", "PR", strength="order")]})
        code, out = self.run_mode("record", "csf", links, "--evaluation", evaluation, "--model", "test-model")
        self.assertEqual(code, 0, out)
        self.assertIn("csf: 3 links drafted, 1 added as missing, 3 for your review", out)
        records = list(config.DEPENDENCY_LOG.glob("*_dependencies_csf.json"))  # write-once: as handed in
        self.assertEqual(len(records), 1)
        record = json.loads(records[0].read_text(encoding="utf-8"))
        self.assertEqual(record["model"], "test-model")
        self.assertEqual(len(record["output_snapshot"]["links"]), 3)
        self.assertEqual(record["evaluation"]["missing"][0]["prerequisite"], "RS.MA")
        draft = {(x["prerequisite"], x["dependant"]): x for x in json.loads(config.DEPENDENCIES_DRAFT.read_text(encoding="utf-8"))["links"]}
        self.assertEqual(draft[("ID.AM", "PR")]["status"], "pass")
        self.assertIn("Evaluator: too broad", draft[("ID.RA", "DE.AE")]["review_reason"])
        self.assertIn("GOVERN link that is not parallel", draft[("GV", "PR")]["review_reason"])
        self.assertTrue(draft[("RS.MA", "RC.RP")]["review_reason"].startswith("Missing:"))

        code, out = self.run_mode("accept")
        self.assertNotEqual(code, 0)
        self.assertIn("not pass", out)

        ws, header, _ = self.sheet_rows()           # the maintainer: deletes the GV line, writes a why, sets pass
        status_col = header.index("Status") + 1
        why_col = header.index("Why") + 1
        for r in range(2, ws.max_row + 1):
            if ws.cell(r, header.index("Prerequisite") + 1).value == "GV":
                ws.delete_rows(r)
                break
        for r in range(2, ws.max_row + 1):
            if ws.cell(r, header.index("Prerequisite") + 1).value == "ID.RA":
                ws.cell(r, why_col).value = "uses the output of ID.RA: what an attack on these risks looks like"
            if ws.cell(r, 1).value:
                ws.cell(r, status_col).value = "pass"
        ws.parent.save(config.DEPENDENCIES_XLSX)
        code, out = self.run_mode("accept")
        self.assertNotEqual(code, 0)
        self.assertIn("edited since the last import", out)
        sheet_io.import_sheet(sheet_io.load_spec("dependencies"), config.DEPENDENCIES_XLSX, config.DEPENDENCIES_DRAFT,
                              R.LOG)
        code, out = self.run_mode("accept")
        self.assertEqual(code, 0, out)
        accepted = {(x["prerequisite"], x["dependant"]): x for x in json.loads(config.DEPENDENCIES.read_text(encoding="utf-8"))["links"]}
        self.assertEqual(set(accepted), {("ID.AM", "PR"), ("ID.RA", "DE.AE"), ("RS.MA", "RC.RP")})
        self.assertEqual(accepted[("ID.AM", "PR")]["decided_by"], "drafter")
        self.assertEqual(accepted[("ID.RA", "DE.AE")]["decided_by"], "maintainer")
        self.assertEqual(accepted[("RS.MA", "RC.RP")]["decided_by"], "evaluator")
        self.assertFalse(config.DEPENDENCIES_DRAFT.exists())                   # review closed: one copy of the tree
        self.assertFalse(config.DEPENDENCIES_XLSX.exists())
        self.assertNotIn("status", accepted[("ID.AM", "PR")])
        records = list(config.DEPENDENCY_LOG.glob("*_dependencies_accepted.json"))
        self.assertEqual(len(records), 1)
        self.assertEqual(len(json.loads(records[0].read_text(encoding="utf-8"))["accepted_snapshot"]), 3)

    def test_a_broken_draft_is_rejected_whole_and_judgement_is_left_for_review(self):
        links = self.write("links.json", {"links": [link("ID.AM", "PR"), link("ID.ZZ", "PR"),
                                                    link("ID.RA", "DE", strength="sometimes")]})
        code, out = self.run_mode("record", "csf", links, "--model", "test-model")
        self.assertNotEqual(code, 0)
        self.assertIn("'ID.ZZ' is not a csf function", out)
        self.assertIn("strength 'sometimes'", out)
        self.assertFalse(config.DEPENDENCIES_DRAFT.exists())
        links = self.write("links.json", {"links": [link("ID.AM", "PR", why="")]})   # a missing why: for review
        code, out = self.run_mode("record", "csf", links, "--model", "test-model")
        self.assertEqual(code, 0, out)
        self.assertIn("1 for your review", out)

    def test_input_lists_every_outcome_and_the_sources(self):
        code, out = self.run_mode("input", "ai_rmf")
        self.assertEqual(code, 0, out)
        doc = json.loads((config.DEPENDENCY_WORK / "input_ai_rmf.json").read_text(encoding="utf-8"))
        self.assertEqual(len(doc["subcategories"]), 72)
        self.assertEqual(doc["govern"], "GOVERN")
        self.assertEqual(set(doc["sources"]), {"ai_rmf_outcome", "ai_rmf_suggested_actions",
                                               "ai_rmf_profile_template", "ai_rmf_1_0"})
        self.assertTrue(all(s["held"] for s in doc["sources"].values()))


if __name__ == "__main__":
    unittest.main()
