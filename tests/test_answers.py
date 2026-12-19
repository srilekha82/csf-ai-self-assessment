"""answers.py on hand-made lines: the cells a quick line is rated on (blank, lower, same, raised, under Not
applicable), the level checks and their lowering, evidence by Document ID, What you do, and the rows whose priority
rose. No workbook: the lines are dicts of the shape read_lines() gives."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import answers as A  # noqa: E402

L = json.loads((ROOT / "tests" / "fixtures" / "questionnaire_layout.json").read_text(encoding="utf-8"))   # frozen copy


def setUpModule():
    A.use_layout(L)


def tearDownModule():
    from config import QUESTIONNAIRE_LAYOUT
    A.use_layout(QUESTIONNAIRE_LAYOUT)


S = {int(v[0]) if v[0].isdigit() else v: v for v in L["status_values"]}
STAFF, MONTHLY, NONE = L["done_by"]["staff"], L["how_often"]["monthly"], L["how_often"]["none"]
HELD = ["yes", "partly"]
RULES = {"effective_cells": {"cells": ["status", "done_by", "how_often", "who", "evidence", "note"],
                             "raised_takes_none": True},
         "evidence_lowering": {"no_process": {"from_level": 2, "needs": ["done_by", "how_often"],
                                              "points_on": ["full", "external"]},
                               "no_evidence": {"from_level": 2, "held": HELD}, "no_record": {"from_level": 3, "held": HELD},
                               "soa_only": {"from_level": 3}, "no_owner": {"from_level": 3},
                               "no_schedule": {"from_level": 3, "how_often": "none"}}}
DOCS = {"D01": {"kind": "policy", "have": "yes", "title": ""}, "R01": {"kind": "record", "have": "partly", "title": ""},
        "D02": {"kind": "policy", "have": "no", "title": ""}, "Y01": {"kind": None, "have": "yes", "title": ""}}


def line(kind="full", points=0, header=None, **cells):
    base = {k: "" for k in ("status", "done_by", "how_often", "who", "evidence", "note", "what_you_do")}
    return {"id": "X", "kind": kind, "points": points, "header": header, "values": {}, "cells": {**base, **cells}}


HEADER = line("header", status=S[2], done_by=STAFF, how_often=MONTHLY, evidence="D01", who="IT")


class Effective(unittest.TestCase):
    def test_a_blank_quick_line_takes_its_category(self):
        cells, how = A.effective(line("quick", header=HEADER), RULES)
        self.assertEqual((cells["status"], cells["evidence"], how), (S[2], "D01", "with_category"))

    def test_lower_or_same_borrows_the_blanks(self):
        cells, how = A.effective(line("quick", header=HEADER, status=S[1]), RULES)
        self.assertEqual((cells["status"], cells["done_by"], how), (S[1], STAFF, "own"))
        self.assertFalse(A.raised(line("quick", header=HEADER, status=S[2])))

    def test_a_raised_line_takes_none(self):
        raised = line("quick", header=HEADER, status=S[3])
        self.assertTrue(A.raised(raised))
        cells, _ = A.effective(raised, RULES)
        self.assertEqual((cells["evidence"], cells["done_by"]), ("", ""))
        self.assertEqual(A.check(raised, cells, DOCS, RULES)["level"], 1)       # nothing of its own: lowered

    def test_under_not_applicable(self):
        na = line("header", status=S["Not applicable"], note="No premises")
        cells, _ = A.effective(line("quick", header=na), RULES)
        self.assertEqual(cells["status"], S["Not applicable"])
        self.assertTrue(A.raised(line("quick", header=na, status=S[2])))


class Levels(unittest.TestCase):
    def check(self, kind="full", points=0, **cells):
        row = line(kind, points, **cells)
        return A.check(row, row["cells"], DOCS, RULES)

    def test_each_check_from_its_level(self):
        full = dict(status=S[3], done_by=STAFF, how_often=MONTHLY, who="IT", evidence="D01, R01")
        self.assertEqual(self.check(**full)["level"], 3)
        self.assertEqual(self.check(**{**full, "who": ""})["fails"], ["no_owner"])
        self.assertEqual(self.check(**{**full, "how_often": NONE})["level"], 2)          # no set schedule
        self.assertEqual(self.check(**{**full, "evidence": "D01"})["fails"], ["no_record"])
        self.assertEqual(self.check(**{**full, "evidence": "R01"})["level"], 1)          # a record, no document
        self.assertEqual(self.check(**{**full, "evidence": "D02, R01"})["level"], 1)     # D02 marked No
        self.assertEqual(self.check(**{**full, "done_by": ""})["level"], 1)
        self.assertEqual(self.check(points=3, **full)["fails"], ["no_process"])          # What you do on a full row
        self.assertEqual(self.check("short", points=0, **full)["level"], 3)
        self.assertEqual(self.check(**{**full, "status": S[1], "done_by": ""})["level"], 1)   # 1 needs nothing

    def test_only_held_document_ids_count_never_text(self):
        docs = {**DOCS, "D05": {"kind": "policy", "have": "yes", "title": ""},
                "D07": {"kind": "procedure", "have": "partly", "title": ""}}
        shown = lambda value: (lambda ev: (ev["written"], ev["record"]))(A.evidence(value, docs, HELD))   # noqa: E731
        for value in ("D05", "D05, D07", "D05 and D07", "see D05", "D05 (2025)"):
            self.assertEqual(shown(value), (True, False), value)
        self.assertEqual(shown("D02 policy"), (False, False))                  # D02 marked No: the text adds nothing
        self.assertEqual(shown("the wiki"), (False, False))
        self.assertEqual(shown("R01"), (False, True))                          # a held record
        self.assertEqual(shown("Y01"), (False, False))                         # its own, Kind blank
        self.assertEqual(A.evidence("Y01", docs, HELD)["no_kind"], ["Y01"])
        ev = A.evidence("D01, D77 and the wiki", DOCS, HELD)
        self.assertEqual((ev["unknown"], ev["ids"], ev["free_text"]), (["D77"], ["D01"], True))
        full = dict(status=S[3], done_by=STAFF, how_often=MONTHLY, who="IT")
        self.assertEqual(self.check(**full, evidence="Quarterly access review sheet")["level"], 1)
        self.assertEqual(self.check(**full, evidence="D01 and our access review log")["level"], 2)

    def test_a_blank_have_it_does_not_count(self):
        docs = {**DOCS, "D03": {"kind": "policy", "have": None, "title": ""}}
        ev = A.evidence("D03", docs, HELD)
        self.assertEqual((ev["written"], ev["not_held"], ev["ids"]), (False, ["D03"], []))
        self.assertEqual(A.evidence("R01", DOCS, HELD)["ids"], ["R01"])                    # Partly counts

    def test_what_you_do(self):
        self.assertFalse(A.bad_points("1, 3", 3))
        self.assertFalse(A.bad_points("all", 3))
        self.assertTrue(A.bad_points("4", 3))
        self.assertTrue(A.bad_points("most", 3))
        self.assertEqual(A.point_count("Why it matters: x\nExamples:\nEx1: a\nEx2: b"), 2)
        self.assertEqual(A.point_count("1. a\n2. b\n3. c\nShow: x"), 3)


class Risen(unittest.TestCase):
    def test_only_quick_lines_that_leave_the_grouped_priorities(self):
        lines = [{"id": i, "kind": k} for i, k in (("A", "quick"), ("B", "quick"), ("C", "full"), ("D", "quick"))]
        before = {i: {"priority": "Medium"} for i in "ABCD"}
        after = {"A": {"priority": "High", "usages": [{"name": "Model server"}]}, "B": {"priority": "Medium"},
                 "C": {"priority": "Critical"}, "D": {"priority": "Critical", "usages": []}}
        self.assertEqual(A.risen(lines, before, after),
                         [{"id": "A", "priority": "High", "usages": ["Model server"]},
                          {"id": "D", "priority": "Critical", "usages": []}])


if __name__ == "__main__":
    unittest.main()
