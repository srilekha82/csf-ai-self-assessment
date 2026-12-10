"""Data checks: the committed data, not the code. Run them at the end-to-end step, after the banks are (re)built:
    .venv/bin/python -m unittest discover -s tests -p "check_*.py"
They fail while a bank is missing or two data files disagree. The unit tests (test_*.py) must pass on every change.
check_picks.py, the other data check, runs typical clients through the client scripts on the committed banks."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_bank_age as BA  # noqa: E402
import config as OPT  # noqa: E402
import sheet_io as S  # noqa: E402
import write_questionnaire as WQ  # noqa: E402
from config import AI_AREAS, AI_AREAS_XLSX, AI_SCOPE_RULES  # noqa: E402


class Options(unittest.TestCase):
    """The intake menus, the AI area rules, the CSF scope rules and the certification files agree."""

    def test_every_ai_area_is_reachable(self):
        # every AI area comes from a menu or ai_area_rules; automatic ones (always, any_ai) are never also on a menu.
        # A with-rule may add a menu item too (agents add MCP / tools, which can also be ticked).
        areas = {a["id"] for a in json.loads(AI_AREAS.read_text())["ai_areas"]}
        menu = {q["key"]: [o["value"] for o in q["options"]] for q in OPT.INTAKE_QUESTIONS}
        r = json.loads(AI_SCOPE_RULES.read_text())["ai_area_rules"]
        menus, auto = set(menu["ai_usage"]) | set(menu["ai_components"]), set(r["always"]) | set(r["any_ai"])
        added = {a for adds in list(r["with"].values()) + list(r["role"].values()) for a in adds}
        self.assertEqual(menus | auto | added, areas)
        self.assertFalse(menus & auto)
        self.assertTrue(set(r["role"]) <= set(menu["role"]))
        self.assertTrue(set(r["with"]) <= areas)

    def test_client_roles_cover_every_answer_and_only_known_roles(self):
        rules, qrules = json.loads(AI_SCOPE_RULES.read_text()), json.loads(OPT.AI_QUESTION_RULES.read_text())
        menu = {q["key"]: [o["value"] for o in q["options"]] for q in OPT.INTAKE_QUESTIONS}
        roles = {k: v for k, v in rules["client_roles"].items() if k != "description"}
        self.assertEqual(set(roles), set(menu["role"]) | {"none", "unsure"})
        self.assertTrue({r for v in roles.values() for r in v} <= set(qrules["roles"]))

    def test_every_sector_has_its_bumps_and_every_cert_a_file(self):
        bumps = json.loads(OPT.SCOPE_RULES.read_text())["sector_bumps"]
        self.assertEqual(set(bumps) - {"description"}, set(OPT.SECTORS))
        menu = [o["value"] for o in next(q for q in OPT.INTAKE_QUESTIONS if q["key"] == "certs")["options"]]
        self.assertEqual(set(OPT.CERT_FILES), set(menu) - {"none"})


class CommittedBanks(unittest.TestCase):
    def test_the_committed_banks_have_a_build_date_and_the_limits_exist(self):
        from config import METADATA, bank_path
        limits = json.loads(METADATA.read_text())["question_banks"]
        self.assertEqual(BA.bank_problems("finance", limits={"csf_max_age_days": 10**6, "ai_max_age_days": 10**6},
                                          csf_file=bank_path("finance")), [])
        self.assertTrue({"csf_max_age_days", "ai_max_age_days"} <= set(limits))


class AiAreasSpreadsheet(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.json, xlsx = self.tmp / "a.json", self.tmp / "a.xlsx"
        shutil.copy(AI_AREAS_XLSX, xlsx)
        S.import_sheet(S.load_spec("ai_areas"), xlsx, self.json, self.tmp / "audit.jsonl")

    def test_committed_json_is_the_import_of_the_committed_spreadsheet(self):
        committed = json.loads(AI_AREAS.read_text())
        self.assertEqual(committed["source_sha"], S.audit.sha(AI_AREAS_XLSX))
        self.assertEqual(json.loads(self.json.read_text())["ai_areas"], committed["ai_areas"])
        ids = [a["id"] for a in committed["ai_areas"]]
        self.assertEqual(len(ids), len(set(ids)))


class QuestionnaireTemplate(unittest.TestCase):
    """The questionnaire template is laid out by hand in Excel: fail if it drifts from the data it shows."""

    def test_the_template_matches_the_data(self):
        import openpyxl
        from openpyxl.utils.cell import range_boundaries
        from config import AI_AREAS, AI_AREA_LABELS, AI_QUESTION_RULES, QUESTIONNAIRE_TEMPLATE
        wb = openpyxl.load_workbook(QUESTIONNAIRE_TEMPLATE)
        text = WQ.TEXT
        for framework, spec in WQ.FRAMEWORKS.items():
            ws = wb[spec["sheet"]]
            heads = [c.value for c in ws[WQ.HEADER_ROW]]
            self.assertEqual(heads, WQ.headers(framework), framework)
            self.assertIn(spec["sheet"], text["instructions"], framework)               # its instruction line
            lists = {range_boundaries(str(dv.sqref))[0]: dv.formula1.strip('"').split(",")
                     for dv in ws.data_validations.dataValidation}
            self.assertEqual(lists[heads.index("Status") + 1], text["status_values"], framework)
            self.assertNotIn(heads.index("Who does it (team)") + 1, lists, framework)    # free text
            self.assertTrue(all(dv.showErrorMessage for dv in ws.data_validations.dataValidation), framework)
            for name in text["impact_columns"].values():          # the column: '<name> impact (Yes/No)'
                self.assertEqual(lists[heads.index(f"{name} impact (Yes/No)") + 1], ["Yes", "No"], framework)
            hidden = [h for h in heads if ws.column_dimensions[ws.cell(WQ.HEADER_ROW, heads.index(h) + 1).column_letter].hidden]
            self.assertEqual(hidden, text["hidden_columns"], framework)
        self.assertEqual(wb[WQ.RUN_SHEET].sheet_state, "veryHidden")
        self.assertEqual(wb.sheetnames[0], WQ.README_SHEET)
        inv = json.loads(AI_QUESTION_RULES.read_text())["ai_system_inventory"]
        labels = json.loads(AI_AREA_LABELS.read_text())["labels"]
        areas = [labels[a["id"]] for a in json.loads(AI_AREAS.read_text())["ai_areas"]]
        ws = wb[inv["sheet"]]
        self.assertEqual(ws["A1"].value, inv["instructions"])
        self.assertEqual([c.value for c in ws[2]], [inv["system_column"], *areas, *inv["criticality"]])
        bounds = [(range_boundaries(str(dv.sqref)), dv) for dv in ws.data_validations.dataValidation]
        lists = {b[0]: dv.formula1.strip('"').split(",") for b, dv in bounds}
        self.assertEqual([lists[c] for c in range(2, 2 + len(areas))], [["Yes"]] * len(areas))
        self.assertEqual([lists[2 + len(areas) + i] for i in range(len(inv["criticality"]))],
                         list(inv["criticality"].values()))
        self.assertEqual({b[3] for b, _ in bounds}, {2 + inv["rows"]})
        self.assertTrue(all(dv.showErrorMessage for _, dv in bounds))     # a drop-down refuses a typed value
        choices = [v for vs in inv["criticality"].values() for v in vs] + text["status_values"]
        self.assertEqual([v for v in choices if "," in v], [])          # Excel splits a drop-down list on commas
        notes = {c.value: c.comment.text for c in ws[2] if c.comment}
        self.assertEqual(notes, inv.get("help", {}))                     # each column's help is in the file

    def test_the_file_explains_every_term_it_shows(self):
        # a client, or a Stage 2 agent with only the file, can fill every row (decided by the user 2026-12-04): every
        # column has a header note, every sheet a line in the Read me
        text = WQ.TEXT
        heads = {h for f in WQ.FRAMEWORKS for h in WQ.headers(f)} - set(text["hidden_columns"])
        self.assertEqual(sorted(heads - set(text["column_notes"])), [])
        self.assertTrue(all(v in text["column_notes"]["Status"] for v in text["status_values"]))
        inv = json.loads(OPT.AI_QUESTION_RULES.read_text())["ai_system_inventory"]
        self.assertEqual(set(text["readme"]["sheets"]), {s["sheet"] for s in WQ.FRAMEWORKS.values()} | {inv["sheet"]})
        self.assertEqual(set(text["impact_columns"]), set(json.loads(OPT.AI_QUESTION_RULES.read_text())["impacts"]))
        labels = json.loads(OPT.AI_AREA_LABELS.read_text())
        self.assertEqual(set(labels["short_labels"]), {a["id"] for a in json.loads(AI_AREAS.read_text())["ai_areas"]})
        self.assertTrue(set(labels.get("covered_elsewhere", {})) <= set(labels["short_labels"]))
        self.assertIn("Usage", text["readme"]["areas_intro"])
        self.assertIn("Component", text["readme"]["areas_intro"])


class SuggestedTeams(unittest.TestCase):
    """data/common/suggested_teams.json gives every CSF category of the banks and every AI RMF category its teams,
    from its own list of teams."""

    def test_every_category_has_known_teams(self):
        st = json.loads(OPT.SUGGESTED_TEAMS.read_text())
        known = set(st["teams"])
        csf = {sid.split("-")[0] for sec in OPT.SECTORS for sid in json.loads(OPT.bank_path(sec).read_text())["questions"]}
        self.assertEqual(set(st["csf"]), csf)
        ai = {s["subcategory_id"].rsplit(".", 1)[0] for f in json.loads(OPT.AI_CORE.read_text())["functions"] for s in f["subcategories"]}
        self.assertEqual(set(st["ai_rmf"]), ai)
        used = {t for v in [*st["csf"].values(), *st["ai_rmf"].values()] for t in v}
        self.assertTrue(used <= known, used - known)
        self.assertTrue(set(st["not_building"]) | set(st["not_building"].values()) <= known)
        self.assertTrue(all(1 <= len(v) <= 2 for v in [*st["csf"].values(), *st["ai_rmf"].values()]))


class QuestionnaireRows(unittest.TestCase):
    """data/ai/questionnaire_rows.json (one row per subcategory, decided by the user) covers the committed banks:
    every bank question is a bullet's source or listed in not_bullets, once. A rebuilt bank fails here until the
    layout is updated."""

    @classmethod
    def setUpClass(cls):
        cls.layout = json.loads(OPT.AI_QUESTIONNAIRE_ROWS.read_text())
        cls.banks = {b: json.loads(OPT.ai_bank_path(b).read_text())["subcategories"] for b in OPT.AI_QUESTION_BANKS}

    def test_every_ai_rmf_bank_question_is_accounted_for_once(self):
        layout, problems = self.layout["ai_rmf"], []
        self.assertEqual(set(layout), {s for b in self.banks.values() for s in b})
        roles = set(json.loads(OPT.AI_QUESTION_RULES.read_text())["roles"])
        for sid, spec in layout.items():
            qs = self.banks[spec["bank"]][sid]["questions"]
            used = [n for b in spec["bullets"] for n in b["from"]]
            dropped = [int(n) for n in spec.get("not_bullets", {})]
            if sorted(set(used) | set(dropped)) != list(range(1, len(qs) + 1)) or set(used) & set(dropped):
                problems.append(f"{sid}: bank questions {list(range(1, len(qs) + 1))}, bullets {sorted(set(used))}, "
                                f"not_bullets {dropped}")
            for b in spec["bullets"]:
                if spec["bank"] == "foundation" and not (b.get("roles") and set(b["roles"]) <= roles):
                    problems.append(f"{sid}: an organisation-wide bullet needs its roles: {b['text'][:40]}")
                if not b["from"] and spec["bank"] == "areas" and not b.get("areas"):
                    problems.append(f"{sid}: a new area bullet needs its areas: {b['text'][:40]}")
            if "joined_into" in spec:
                if spec["joined_into"] not in layout or "joined_into" in layout[spec["joined_into"]]:
                    problems.append(f"{sid}: joined into {spec['joined_into']}, which is not a row")
                continue
            q = spec.get("question")
            per_role = {"consumer", "producer", "both"}
            if not (isinstance(q, str) and q) and not (isinstance(q, dict) and set(q) in (per_role, per_role | {"none"})):
                problems.append(f"{sid}: the core question must be text or one per role (consumer, producer, both, "
                                f"optionally none)")
            show = spec.get("show")
            if not show or (isinstance(show, dict) and not (isinstance(q, dict) and set(show) == set(q))):
                problems.append(f"{sid}: no Show line, or not one per role of its core question")
            if "none" in (q if isinstance(q, dict) else {}) and not any("none" in b.get("roles", []) for b in spec["bullets"]):
                problems.append(f"{sid}: a core question for none needs bullets for none")
            if "themes" in spec:
                subs = [sid] + [s for s, v in layout.items() if v.get("joined_into") == sid]
                want = [[s, i] for s in subs for i in range(1, len(layout[s]["bullets"]) + 1)]
                items = [it for th in spec["themes"] for it in th["bullets"]]
                if sorted(items) != sorted(want):
                    problems.append(f"{sid}: every bullet of the row must be in exactly one theme")
        self.assertEqual(problems, [])

    def test_every_external_subcategory_has_a_row(self):
        bank = json.loads(OPT.AI_BANK_EXTERNAL.read_text())["subcategories"]
        layout = self.layout["external"]
        self.assertEqual(set(layout), set(bank))
        for sid, spec in layout.items():
            used = sorted({n for b in spec["bullets"] for n in b["from"]})
            self.assertEqual(used, list(range(1, len(bank[sid]["questions"]) + 1)), sid)
            self.assertTrue(spec["short_name"] and spec["question"] and spec["show"], sid)

    def test_every_csf_category_has_a_default_impact(self):
        impacts = json.loads(OPT.CSF_CATEGORY_IMPACTS.read_text())["categories"]
        known = set(json.loads(OPT.AI_QUESTION_RULES.read_text())["impacts"])
        cats = {sid.split("-")[0] for sec in OPT.SECTORS
                for sid in json.loads(OPT.bank_path(sec).read_text())["questions"]}
        self.assertEqual(set(impacts), cats)
        self.assertTrue(all(v and set(v) <= known for v in impacts.values()))




if __name__ == "__main__":
    unittest.main()


class SoaTemplate(unittest.TestCase):
    """templates/soa_template.xlsx matches prefill_rules.json soa: its sheet, columns with their notes, every ISO
    27001:2022 Annex A control written as text, and its drop-down lists."""

    def test_the_soa_template_matches_the_rules(self):
        import openpyxl
        from openpyxl.utils.cell import range_boundaries
        from read_soa import annex_a_ids
        rules = json.loads(OPT.PREFILL_RULES.read_text())["soa"]
        ws = openpyxl.load_workbook(OPT.SOA_TEMPLATE)[rules["sheet"]]
        heads = [c.value for c in ws[rules["header_row"]]]
        self.assertEqual(heads, list(rules["columns"].values()))
        self.assertEqual({c.value: c.comment.text for c in ws[rules["header_row"]] if c.comment}, rules["column_notes"])
        ids = [ws.cell(r, 1).value for r in range(rules["header_row"] + 1, ws.max_row + 1)]
        self.assertEqual(ids, ["A." + c.split(": ")[1] for c in annex_a_ids()])
        lists = {range_boundaries(str(dv.sqref))[0]: dv.formula1.strip('"').split(",")
                 for dv in ws.data_validations.dataValidation}
        self.assertEqual(lists, {heads.index(rules["columns"]["applicable"]) + 1: rules["applicable_values"],
                                 heads.index(rules["columns"]["status"]) + 1: rules["status_values"]})
        self.assertEqual(set(rules["status_words"]), set(rules["status_values"]))
        self.assertEqual(set(rules["header_synonyms"]), set(rules["columns"]))


class PrefillRules(unittest.TestCase):
    """prefill_rules.json: the prefill writes only How you do it, Who does it and Evidence (never Status or any other
    column a person picks), every nudge row is a real CSF or AI RMF outcome, and every answer it reads has a text."""

    def setUp(self):
        self.rules = json.loads(OPT.PREFILL_RULES.read_text())

    def test_only_how_who_and_evidence_are_ever_written(self):
        self.assertEqual(self.rules["columns"], {"how": "How you do it (process)", "who": "Who does it (team)",
                                                 "evidence": "Evidence (document / record)"})
        self.assertNotIn("Status", self.rules["columns"].values())
        client = json.loads(OPT.QUESTIONNAIRE_TEXT.read_text())["client_columns"]
        self.assertTrue(set(self.rules["columns"].values()) <= set(client))

    def test_every_question_feeds_a_nudge_and_each_text_is_a_prompt(self):
        """A question is asked only if an answer to it lands on a row; every nudge text is an instruction that starts
        with one of shading.prompt_starts ("In brief: ..."), written in grey italic for people to replace, never
        a claim about the client (decided by the user 2026-12-08)."""
        used = {n["key"] for n in self.rules["nudges"] if n["source"] == "questions"}
        self.assertEqual(sorted({q["key"] for q in self.rules["questions"]} - used), [])
        starts = tuple(self.rules["shading"]["prompt_starts"])
        for n in self.rules["nudges"]:
            for value, text in n["text"].items():
                with self.subTest(f"{n['key']} {value}"):
                    self.assertTrue(text.startswith(starts), text)

    def test_every_nudge_row_is_an_outcome_and_every_answer_has_a_text(self):
        csf = {s["subcategory_id"] for s in json.loads(OPT.CSF_CORE.read_text())["subcategories"]
               if not s["subcategory_text"].startswith("[Withdrawn")}
        ai = {s["subcategory_id"] for f in json.loads(OPT.AI_CORE.read_text())["functions"]
              for s in f["subcategories"]}
        options = {"questions": {q["key"]: q["options"] for q in self.rules["questions"]},
                   "csf_intake": {q["key"]: q["options"] for q in OPT.INTAKE_QUESTIONS}}
        gate = {o["value"] for o in next(q for q in OPT.INTAKE_QUESTIONS if q["key"] == "ai_in_use")["options"]}
        for n in self.rules["nudges"]:
            with self.subTest(n["key"]):
                values = [o["value"] for o in options[n["source"]][n["key"]]]
                self.assertEqual(set(n["text"]), set(values))
                self.assertTrue(set(n.get("who", {})) <= set(values))
                self.assertTrue(set(n["rows"]) <= {"csf", "ai", "external"})
                for sheet, rows in n["rows"].items():
                    self.assertEqual(sorted(set(rows) - (ai if sheet == "ai" else csf)), [])
                    self.assertEqual(len(rows), len(set(rows)))
                for key, allowed in n.get("when", {}).items():
                    self.assertEqual(key, "ai_in_use")
                    self.assertTrue(set(allowed) <= gate)


class DependencyTree(unittest.TestCase):
    def test_the_accepted_tree_passes_every_check(self):
        """Real ids, levels that match them, no cycle, every NIST-stated quote found in its source, a why for the rest
        (record_dependencies.py check)."""
        import dependencies
        from config import ROADMAP_RULES
        rules = json.loads(ROADMAP_RULES.read_text())["dependency_rules"]
        self.assertEqual(dependencies.check(dependencies.load(), rules), [])


class ProfileTemplateOutcomes(unittest.TestCase):
    """Both profile templates carry NIST's outcome text exactly as the core JSON has it (csf2_core.json,
    ai_rmf_core.json): one wording for the questions, the profiles and the reports."""

    def test_template_outcomes_match_the_core_json(self):
        import openpyxl
        core = {
            "csf": ({x["subcategory_id"]: x["subcategory_text"]
                     for x in json.loads(OPT.CSF_CORE.read_text())["subcategories"]}, "CSF Outcome Description"),
            "ai_rmf": ({x["subcategory_id"]: x["outcome"] for f in json.loads(OPT.AI_CORE.read_text())["functions"]
                        for x in f["subcategories"]}, "Outcome Description"),
        }
        for spec, (texts, header) in core.items():
            ws = openpyxl.load_workbook(OPT.PROFILE_TEMPLATES[spec])[OPT.PROFILE_SHEETS[spec]]
            col = [c.column for c in ws[1] if c.value == header][0]
            rows = {str(ws.cell(r, 1).value or "").strip(): ws.cell(r, col).value for r in range(2, ws.max_row + 1)}
            wrong = [sid for sid, text in rows.items() if sid in texts and text != texts[sid]]
            self.assertEqual(wrong, [], f"{spec}: outcome text differs from the core JSON")
