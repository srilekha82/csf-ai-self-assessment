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
        areas = {a["id"] for a in json.loads(AI_AREAS.read_text(encoding="utf-8"))["ai_areas"]}
        menu = {q["key"]: [o["value"] for o in q["options"]] for q in OPT.INTAKE_QUESTIONS}
        r = json.loads(AI_SCOPE_RULES.read_text(encoding="utf-8"))["ai_area_rules"]
        menus, auto = set(menu["ai_usage"]) | set(menu["ai_components"]), set(r["always"]) | set(r["any_ai"])
        added = {a for adds in list(r["with"].values()) + list(r["role"].values()) for a in adds}
        self.assertEqual(menus | auto | added, areas)
        self.assertFalse(menus & auto)
        self.assertTrue(set(r["role"]) <= set(menu["role"]))
        self.assertTrue(set(r["with"]) <= areas)

    def test_client_roles_cover_every_answer_and_only_known_roles(self):
        rules, qrules = json.loads(AI_SCOPE_RULES.read_text(encoding="utf-8")), json.loads(OPT.AI_QUESTION_RULES.read_text(encoding="utf-8"))
        menu = {q["key"]: [o["value"] for o in q["options"]] for q in OPT.INTAKE_QUESTIONS}
        roles = {k: v for k, v in rules["client_roles"].items() if k != "description"}
        self.assertEqual(set(roles), set(menu["role"]) | {"none", "unsure"})
        self.assertTrue({r for v in roles.values() for r in v} <= set(qrules["definitions"]["roles"]["kinds"]))

    def test_every_cert_has_a_file(self):
        menu = [o["value"] for o in next(q for q in OPT.INTAKE_QUESTIONS if q["key"] == "certs")["options"]]
        self.assertEqual(set(OPT.CERT_FILES), set(menu) - {"none"})


class CommittedBanks(unittest.TestCase):
    def test_the_committed_banks_have_a_build_date_and_the_limits_exist(self):
        from config import METADATA, bank_path
        limits = json.loads(METADATA.read_text(encoding="utf-8"))["question_banks"]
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
        committed = json.loads(AI_AREAS.read_text(encoding="utf-8"))
        self.assertEqual(committed["source_sha"], S.audit.sha(AI_AREAS_XLSX))
        self.assertEqual(json.loads(self.json.read_text(encoding="utf-8"))["ai_areas"], committed["ai_areas"])
        ids = [a["id"] for a in committed["ai_areas"]]
        self.assertEqual(len(ids), len(set(ids)))


class QuestionnaireTemplate(unittest.TestCase):
    """The questionnaire template is laid out by hand in Excel: fail if it drifts from the data it shows."""

    def test_the_template_matches_the_data(self):
        import openpyxl
        from openpyxl.utils.cell import range_boundaries
        from config import AI_AREAS, AI_USAGE_RULES, QUESTIONNAIRE_TEMPLATE, ai_usage_sheet
        wb = openpyxl.load_workbook(QUESTIONNAIRE_TEMPLATE)
        layout, text = WQ.LAYOUT, WQ.TEXT
        drop_downs = {"Status": layout["status_values"], "Done by": list(layout["done_by"].values()),
                      "How often": list(layout["how_often"].values())}
        for framework, spec in WQ.FRAMEWORKS.items():
            ws = wb[spec["sheet"]]
            heads = [c.value for c in ws[WQ.HEADER_ROW]]
            self.assertEqual(heads, WQ.headers(framework), framework)
            self.assertIn(spec["sheet"], text["instructions"], framework)               # its instruction line
            lists = {range_boundaries(str(dv.sqref))[0]: dv.formula1.strip('"').split(",")
                     for dv in ws.data_validations.dataValidation}
            self.assertEqual({heads[c - 1]: v for c, v in lists.items()}, drop_downs, framework)   # the rest is typed
            self.assertTrue(all(dv.showErrorMessage for dv in ws.data_validations.dataValidation), framework)
            self.assertEqual([h for h in heads if "impact" in h.lower()], [], framework)   # priority is from the intake
            hidden = [h for h in heads if ws.column_dimensions[ws.cell(WQ.HEADER_ROW, heads.index(h) + 1).column_letter].hidden]
            self.assertEqual(hidden, layout["hidden_columns"], framework)
            self.assertEqual(ws.conditional_formatting._cf_rules, {}, framework)    # static: no conditional formats
        self.assertEqual(wb[WQ.RUN_SHEET].sheet_state, "veryHidden")
        self.assertEqual(wb.sheetnames[0], WQ.README_SHEET)
        self.assertTrue({"Category row", "Quick line"} <= set(wb.named_styles))  # the row styles the writer applies
        docs = wb[layout["sheets"]["documents"]]
        self.assertEqual([c.value for c in docs[WQ.HEADER_ROW]], layout["documents"]["columns"])
        doc_lists = {docs.cell(WQ.HEADER_ROW, range_boundaries(str(dv.sqref))[0]).value: dv.formula1.strip('"').split(",")
                     for dv in docs.data_validations.dataValidation}
        self.assertEqual(doc_lists, {"Kind": list(layout["documents"]["kinds"].values()),
                                     "Have it?": list(layout["documents"]["have_it"].values())})
        inv = ai_usage_sheet(AI_USAGE_RULES)
        usage_areas = {a["id"] for a in json.loads(AI_AREAS.read_text(encoding="utf-8"))["ai_areas"] if a["kind"] == "usage"}
        every_area = {a["id"] for a in json.loads(AI_AREAS.read_text(encoding="utf-8"))["ai_areas"]}
        self.assertEqual(set(inv["areas"]), usage_areas)                 # the Area drop-down: every usage area
        reached = {a for v in inv["assets"].values() for a in v} | set(inv["always"]) | \
            {a for by in inv["reach"].values() for v in by.values() for a in v}
        self.assertTrue(reached <= every_area, reached - every_area)
        self.assertTrue(all(v in inv["criticality"][h] for h, by in inv["reach"].items() for v in by))
        self.assertEqual(list(inv["assets"]), layout["ai_usage"]["assets"])     # the rules answer every asset choice
        starter = inv["starter_rows"]
        self.assertTrue(set(starter["role"].values()) | set(starter["ai_in_use"].values()) <= usage_areas)
        ws = wb[inv["sheet"]]
        heads = [inv["usage_column"], inv["area_column"], inv["assets_column"], *inv["criticality"]]
        self.assertEqual([c.value for c in ws[2]], heads)
        bounds = [(range_boundaries(str(dv.sqref)), dv) for dv in ws.data_validations.dataValidation]
        lists = {b[0]: dv.formula1.strip('"').split(",") for b, dv in bounds}
        self.assertEqual([lists[c] for c in range(2, len(heads) + 1)],
                         [list(inv["areas"].values()), list(inv["assets"]), *inv["criticality"].values()])
        self.assertEqual({b[3] for b, _ in bounds}, {2 + inv["rows"]})
        self.assertTrue(all(dv.showErrorMessage for _, dv in bounds))     # a drop-down refuses a typed value
        choices = [v for vs in lists.values() for v in vs] + [v for vs in drop_downs.values() for v in vs] + \
            [v for vs in doc_lists.values() for v in vs]
        self.assertEqual([v for v in choices if "," in v], [])          # Excel splits a drop-down list on commas
        self.assertEqual(set(inv["help"]), set(heads))                   # each column's help is in the file

    def test_the_file_explains_every_term_it_shows(self):
        # a client, or a Stage 2 agent with only the file, can fill every row (decided by the user 2026-12-04): every
        # column has a header note, every sheet a line in the Read me
        text = WQ.TEXT
        layout = WQ.LAYOUT
        heads = {h for f in WQ.FRAMEWORKS for h in WQ.headers(f)} - set(layout["hidden_columns"])
        self.assertEqual(sorted(heads - set(text["column_notes"])), [])       # the new columns too
        self.assertEqual(sorted(set(layout["documents"]["columns"]) - set(text["documents"]["column_notes"])), [])
        self.assertTrue(all(v.split(" (")[0] in text["column_notes"]["Status"] for v in layout["status_values"]))
        self.assertEqual(set(text["readme"]["sheets"]), {s for k, s in layout["sheets"].items()})
        self.assertEqual(set(text["impact_columns"]), set(json.loads(OPT.AI_QUESTION_RULES.read_text(encoding="utf-8"))["definitions"]["impacts"]))
        labels = json.loads(OPT.AI_AREA_LABELS.read_text(encoding="utf-8"))
        self.assertEqual(set(labels["short_labels"]), {a["id"] for a in json.loads(AI_AREAS.read_text(encoding="utf-8"))["ai_areas"]})
        self.assertTrue(set(labels.get("covered_elsewhere", {})) <= set(labels["short_labels"]))
        self.assertIn("Usage", text["readme"]["areas_intro"])
        self.assertIn("Component", text["readme"]["areas_intro"])


class SuggestedTeams(unittest.TestCase):
    """data/common/suggested_teams.json gives every CSF category of the banks and every AI RMF category its teams,
    from its own list of teams."""

    def test_every_category_has_known_teams(self):
        st = json.loads(OPT.SUGGESTED_TEAMS.read_text(encoding="utf-8"))
        known = set(st["teams"])
        csf = {sid.split("-")[0] for sec in OPT.SECTORS for sid in json.loads(OPT.bank_path(sec).read_text(encoding="utf-8"))["questions"]}
        self.assertEqual(set(st["csf"]), csf)
        ai = {s["subcategory_id"].rsplit(".", 1)[0] for f in json.loads(OPT.AI_CORE.read_text(encoding="utf-8"))["functions"] for s in f["subcategories"]}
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
        cls.layout = json.loads(OPT.AI_QUESTIONNAIRE_ROWS.read_text(encoding="utf-8"))
        cls.banks = {b: json.loads(OPT.ai_bank_path(b).read_text(encoding="utf-8"))["subcategories"] for b in OPT.AI_QUESTION_BANKS}

    def test_every_ai_rmf_bank_question_is_accounted_for_once(self):
        import rows_harness
        layout = self.layout["ai_rmf"]
        self.assertEqual(set(layout), {s for b in self.banks.values() for s in b})
        roles = set(json.loads(OPT.AI_QUESTION_RULES.read_text(encoding="utf-8"))["definitions"]["roles"]["kinds"])
        problems = [p for sid, spec in layout.items()
                    for p in rows_harness.row_problems(sid, spec, layout, self.banks, roles)]
        self.assertEqual(problems, [])

    def test_every_row_says_who_decided_it(self):
        # agent: stored because it passed the evaluator; human: a person decided it (the eval set's gold)
        self.assertEqual({sid: spec.get("decided_by") for sid, spec in self.layout["ai_rmf"].items()
                          if spec.get("decided_by") not in ("agent", "human")}, {})

    def test_no_user_reads_words_about_building_ai(self):
        import rows_harness
        self.assertEqual([p for sid, spec in self.layout["ai_rmf"].items()
                          for p in rows_harness.build_word_problems(sid, spec)], [])

    def test_every_external_subcategory_has_a_row(self):
        bank = json.loads(OPT.AI_BANK_EXTERNAL.read_text(encoding="utf-8"))["subcategories"]
        layout = self.layout["external"]
        self.assertEqual(set(layout), set(bank))
        for sid, spec in layout.items():
            used = sorted({n for b in spec["bullets"] for n in b["from"]})
            self.assertEqual(used, list(range(1, len(bank[sid]["questions"]) + 1)), sid)
            self.assertTrue(spec["short_name"] and spec["question"] and spec["show"], sid)



class PriorityData(unittest.TestCase):
    """The priority method's data (wiki: Scoring): category profiles, exposure rules, answer levels."""

    @classmethod
    def setUpClass(cls):
        cls.rules = json.loads(OPT.SCORING_RULES.read_text(encoding="utf-8"))
        cls.exposure = json.loads(OPT.EXPOSURE_RULES.read_text(encoding="utf-8"))
        cls.profiles = {fw: json.loads(p.read_text(encoding="utf-8")) for fw, p in OPT.CATEGORY_PROFILES.items()}
        csf = [s["subcategory_id"] for s in json.loads(OPT.CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
               if not s["subcategory_text"].startswith("[Withdrawn")]
        ai = [s["subcategory_id"] for f in json.loads(OPT.AI_CORE.read_text(encoding="utf-8"))["functions"]
              for s in f["subcategories"]]
        cls.core = {"csf": csf, "ai_rmf": ai}
        cls.menus = {q["key"]: {o["value"] for o in q["options"]} for q in OPT.INTAKE_QUESTIONS}
        cls.menus.update({c["key"]: {"1"} for c in OPT.INTAKE_CHECKS})

    def valid_profile(self, prof: dict, where: str):
        import priority as P
        self.assertTrue(prof["impacts"] and set(prof["impacts"]) <= set(P.IMPACTS), where)
        self.assertIn(prof["directness"], self.rules["directness_steps"], where)
        self.assertIn(prof["reach"], self.rules["reach_caps"], where)
        # harm says how a gap acts on its own: only, and always, for a row that leads to harm by itself
        self.assertEqual("harm" in prof, prof["directness"] == "by_itself", where)
        if "harm" in prof:
            self.assertIn(prof["harm"], {"lets_in", "continues", "continues_unseen"}, where)

    def test_the_impacts_in_the_data_are_the_ones_priority_works_out(self):
        import priority as P
        usage = {c["impact"] for c in self.rules["ai_usage_limits"]["columns"].values()}
        answers = {imp for by_value in self.rules["answer_levels"].values() for e in by_value.values() for imp in e}
        self.assertEqual(usage, set(P.IMPACTS))
        self.assertLessEqual(answers, set(P.IMPACTS))
        self.assertIn(self.rules["assets_starts_from"], P.IMPACTS)

    def test_every_category_has_one_valid_profile(self):
        import re
        import priority as P
        for fw, doc in self.profiles.items():
            cats = {P.category_of(sid) for sid in self.core[fw]}
            self.assertEqual(set(doc["categories"]), cats, fw)
            for cat, prof in doc["categories"].items():
                self.valid_profile(prof, cat)
                used = set(re.findall(r"\{(\w+)\}", prof["line"]))
                self.assertTrue(used <= set(prof["impacts"]), f"{cat}: {used - set(prof['impacts'])}")

    def test_every_exception_is_a_subcategory_with_a_reason(self):
        import priority as P
        for fw, doc in self.profiles.items():
            for sid, ex in doc["exceptions"].items():
                self.assertIn(sid, self.core[fw], sid)
                self.assertTrue(ex.get("reason", "").strip(), sid)
                self.assertTrue(set(ex) - {"reason"} <= {"directness", "harm", "reach", "impacts", "add_impacts"}, sid)
                prof = {**doc["categories"][P.category_of(sid)], **{k: v for k, v in ex.items() if k != "reason"}}
                prof["impacts"] = list(dict.fromkeys(prof["impacts"] + prof.pop("add_impacts", [])))
                if prof["directness"] != "by_itself":
                    prof.pop("harm", None)                    # the category's harm only applies by itself
                self.valid_profile(prof, sid)

    def clause_ok(self, clause: dict, where: str):
        if "all" in clause or "any" in clause:
            for c in clause.get("all", clause.get("any")):
                self.clause_ok(c, where)
        elif "intake" in clause:
            values = clause["includes"] if "includes" in clause else [clause["is"]]
            self.assertTrue(set(values) <= self.menus[clause["intake"]], where)
        elif "usage" in clause:
            inv = OPT.ai_usage_sheet()
            options = inv["assets"] if clause["usage"] == inv["assets_column"] else inv["criticality"][clause["usage"]]
            self.assertTrue(set(clause["in"]) <= set(options), where)
        elif "usage_area" in clause:
            self.assertIn(clause["usage_area"], OPT.ai_usage_sheet()["areas"],
                          where)
        else:
            self.assertEqual(clause, {"usage_rows": "none"}, where)

    def test_every_exposure_rule_has_a_condition_and_reasons_on_real_protections(self):
        core = set(self.core["csf"]) | set(self.core["ai_rmf"])
        entries = {**self.exposure["ai_usages"], **self.exposure["other_conditions"]}
        self.assertIn(self.rules["governance"]["condition"], entries)
        for key, e in entries.items():
            self.assertTrue(e["name"] and e["when"]["any"], key)
            self.clause_ok(e["when"], key)
            for eff in e["effects"]:
                self.assertTrue(eff["protections"] and set(eff["protections"]) <= core, key)
                self.assertTrue(eff.get("reason", "").strip(), key)   # it only raises or explains: always says why
                for fact, value in eff.get("change", {}).items():
                    self.assertIn(fact, {"directness", "harm", "reach", "worst_case"}, key)
                    if fact == "harm":
                        self.assertIn(value, {"lets_in", "continues", "continues_unseen"}, key)
                    if fact == "directness":
                        self.assertIn(value, self.rules["directness_steps"], key)
                    if fact == "reach":
                        self.assertIn(value, self.rules["reach_caps"], key)

    def test_answer_levels_cover_every_answer_of_the_questions_that_set_a_worst_case(self):
        for key, by in self.rules["answer_levels"].items():
            menu = self.menus[key] if self.menus[key] != {True, False} else {"true", "false"}
            menu = {str(v).lower() if isinstance(v, bool) else v for v in menu}
            self.assertTrue(set(by) <= menu, key)
            if key in ("data_sensitivity", "business_criticality", "people_harm"):   # each sets its impact's level
                self.assertEqual(set(by), menu, key)
            for value, levels in by.items():
                for impact, level in levels.items():
                    self.assertIn(impact, {"data", "operations", "people", "assets"}, (key, value))
                    self.assertTrue(level in (1, 2, 3, 4) or level in ("at least 3", "at least 4", "+1"), (key, value))


    # The highest priority each category can reach, with every answer at its worst and every exposure entry holding.
    # These ceilings are decided on purpose (wiki Scoring, "Ceilings, decided on purpose"): inside rows at most
    # Medium; AI RMF at most High (the MEASURE 2.6 and MANAGE 2.4 watch items included). A change to a profile or an
    # exposure rule that moves one fails here: update this list only when the new ceiling is meant.
    CEILINGS = {
        "Medium": ["GV.OC", "GV.RM", "GV.RR", "GV.PO", "GV.OV", "GV.SC", "ID.AM", "ID.RA", "ID.IM", "RS.MA", "RS.AN",
                   "GOVERN 1", "GOVERN 2", "GOVERN 3", "GOVERN 4", "GOVERN 5", "GOVERN 6",
                   "MAP 1", "MAP 2", "MAP 3", "MAP 4", "MAP 5", "MEASURE 1", "MEASURE 4"],
        "High": ["PR.AT", "DE.AE", "RS.CO", "RS.MI", "RC.RP", "RC.CO",
                 "MEASURE 2", "MEASURE 3", "MANAGE 1", "MANAGE 2", "MANAGE 3", "MANAGE 4"],
        "Critical": ["PR.AA", "PR.DS", "PR.PS", "PR.IR", "DE.CM"],
    }

    def test_each_category_can_reach_only_its_decided_ceiling(self):
        import priority as P
        rules = P.load()
        client = P.Client.__new__(P.Client)   # only profile() is used: it reads the rules alone
        client.rules = rules
        effects = {}
        for entry in rules["entries"].values():
            for eff in entry["effects"]:
                for sid in eff["protections"]:
                    effects.setdefault(sid, []).append(eff.get("change", {}))
        levels = self.rules["priority_levels"]
        reached = {}
        for sid in self.core["csf"] + self.core["ai_rmf"]:
            prof, _ = client.profile(sid)
            worst = {i: 4 for i in P.IMPACTS}
            for change in effects.get(sid, []):
                prof, worst = P._apply(prof, worst, change, rules)
            cat = P.category_of(sid)
            reached[cat] = max(reached.get(cat, 1), P._severity(prof, worst, rules))
        expected = {cat: levels.index(name) + 1 for name, cats in self.CEILINGS.items() for cat in cats}
        self.assertEqual({c: levels[v - 1] for c, v in reached.items()},
                         {c: levels[v - 1] for c, v in expected.items()})


class SoaTemplate(unittest.TestCase):
    """templates/soa_template.xlsx matches prefill_rules.json soa: its sheet, columns with their notes, every ISO
    27001:2022 Annex A control written as text, and its drop-down lists."""

    def test_the_soa_template_matches_the_rules(self):
        import openpyxl
        from openpyxl.utils.cell import range_boundaries
        from read_soa import annex_a_ids
        rules = json.loads(OPT.PREFILL_RULES.read_text(encoding="utf-8"))["soa"]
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
    """prefill_rules.json: the prefill writes only the Note, Who does it and Evidence (never Status or any other
    column a person picks), and the status whose controls share one line is one an SoA can give."""

    def setUp(self):
        self.rules = json.loads(OPT.PREFILL_RULES.read_text(encoding="utf-8"))

    def test_only_note_who_and_evidence_are_ever_written(self):
        self.assertEqual(self.rules["columns"], {"note": "Note", "who": "Who does it (team)",
                                                 "evidence": "Evidence (document IDs)"})
        self.assertNotIn("Status", self.rules["columns"].values())
        client = OPT.QUESTIONNAIRE_LAYOUT["client_columns"]
        self.assertTrue(set(self.rules["columns"].values()) <= set(client))

    def test_the_collapsed_status_is_an_soa_status(self):
        self.assertIn(self.rules["csf"]["collapse_status"], self.rules["soa"]["status_order"])


class DocumentCatalogue(unittest.TestCase):
    """document_catalogue.json: valid ids and kinds, every ISO key one NIST's crosswalk knows (and every key it knows
    placed), every AI RMF id a real one, and every outcome given at least one usual document."""

    def setUp(self):
        import documents
        self.d = documents
        self.entries = documents.entries()

    def test_ids_and_kinds(self):
        layout = OPT.QUESTIONNAIRE_LAYOUT["documents"]
        ids = [e["id"] for e in self.entries]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(self.d.ID.match(i) and not i.startswith(layout["own_prefix"]) for i in ids), ids)
        kinds = self.d.catalogue()["kinds"]
        self.assertEqual(set(kinds["written"]) | set(kinds["record"]), set(layout["kinds"]))
        for e in self.entries:
            self.assertIn(e["kind"], layout["kinds"], e["id"])
            self.assertEqual(e["id"][0], "R" if self.d.is_record(e["kind"]) else "D", e["id"])   # R for a record
            self.assertTrue(e.get("iso27001") or e.get("ai_rmf"), e["id"])

    def test_mappings_are_real(self):
        crosswalk = self.d.crosswalk()
        known = {k for keys in crosswalk.values() for k in keys}
        placed = {k for e in self.entries for k in e.get("iso27001", [])}
        self.assertEqual(sorted(placed - known), [])
        self.assertEqual(sorted(known - placed), [])                     # every crosswalk key has a document
        core = json.loads(OPT.AI_CORE.read_text(encoding="utf-8"))
        ai_ids = set(ai_subcategory_ids(core))
        self.assertEqual(sorted({a for e in self.entries for a in e.get("ai_rmf", [])} - ai_ids), [])

    def test_every_csf_outcome_has_a_usual_document(self):
        core = json.loads(OPT.CSF_CORE.read_text(encoding="utf-8"))["subcategories"]
        active = [s["subcategory_id"] for s in core if not s.get("withdrawn")]
        self.assertEqual([s for s in active if s in self.d.crosswalk() and not self.d.usual([s])], [])


class AiRmfCategories(unittest.TestCase):
    def test_every_ai_rmf_category_has_its_text(self):
        """The category rows of the AI RMF sheet show NIST's category text (AI 100-1, Tables 1 to 4)."""
        core = json.loads(OPT.AI_CORE.read_text(encoding="utf-8"))
        import priority
        cats = {c["category_id"]: c["category_text"] for f in core["functions"] for c in f.get("categories", [])}
        needed = {priority.category_of(s) for s in ai_subcategory_ids(core)}
        self.assertEqual(sorted(needed - set(cats)), [])
        self.assertTrue(all(t.strip() for t in cats.values()))


def ai_subcategory_ids(core: dict) -> list[str]:
    return [s["subcategory_id"] for f in core["functions"] for s in f["subcategories"]]


class DependencyTree(unittest.TestCase):
    def test_the_accepted_tree_passes_every_check(self):
        """Real ids, levels that match them, no cycle, every NIST-stated quote found in its source, a why for the rest
        (record_dependencies.py check)."""
        import dependencies
        from config import ROADMAP_RULES
        rules = json.loads(ROADMAP_RULES.read_text(encoding="utf-8"))["dependency_rules"]
        self.assertEqual(dependencies.check(dependencies.load(), rules), [])


class ProfileTemplateOutcomes(unittest.TestCase):
    """Both profile templates carry NIST's outcome text exactly as the core JSON has it (csf2_core.json,
    ai_rmf_core.json): one wording for the questions, the profiles and the reports."""

    def test_template_outcomes_match_the_core_json(self):
        import openpyxl
        core = {
            "csf": ({x["subcategory_id"]: x["subcategory_text"]
                     for x in json.loads(OPT.CSF_CORE.read_text(encoding="utf-8"))["subcategories"]}, "CSF Outcome Description"),
            "ai_rmf": ({x["subcategory_id"]: x["outcome"] for f in json.loads(OPT.AI_CORE.read_text(encoding="utf-8"))["functions"]
                        for x in f["subcategories"]}, "Outcome Description"),
        }
        for spec, (texts, header) in core.items():
            ws = openpyxl.load_workbook(OPT.PROFILE_TEMPLATES[spec])[OPT.PROFILE_SHEETS[spec]]
            col = [c.column for c in ws[1] if c.value == header][0]
            rows = {str(ws.cell(r, 1).value or "").strip(): ws.cell(r, col).value for r in range(2, ws.max_row + 1)}
            wrong = [sid for sid, text in rows.items() if sid in texts and text != texts[sid]]
            self.assertEqual(wrong, [], f"{spec}: outcome text differs from the core JSON")


class EvaluatorChecks(unittest.TestCase):
    """The checks a question evaluator's verdicts are read against (ai_questions.py, ai_external.py) are the numbered
    checks its prompt lists, and the round 2 rechecks are among them."""

    @staticmethod
    def numbered(prompt: str) -> list[str]:
        """The numbers of the checks under the prompt's "## Fail a question" heading."""
        import re
        text = (ROOT / prompt).read_text(encoding="utf-8")
        section = text.split("## Fail a question", 1)[1].split("\n## ", 1)[0]
        return re.findall(r"^(\d+)\. \*\*", section, re.M)

    def test_the_scripts_read_the_checks_the_prompts_list(self):
        import ai_external
        import ai_questions
        for script_checks, rechecks, prompt in (
                (ai_questions.QUESTION_CHECKS, ai_questions.TURN_TWO_RECHECKS, OPT.AI_PROMPTS["questions"][1]),
                (ai_external.EXTERNAL_CHECKS, ai_external.EXTERNAL_TURN_TWO_RECHECKS, OPT.AI_PROMPTS["external"][1])):
            self.assertEqual(script_checks, self.numbered(prompt), prompt)
            self.assertLessEqual(set(rechecks), set(script_checks), prompt)


class Harnesses(unittest.TestCase):
    """Every harness of data/harnesses/ (harness.py) is whole: its module has the hooks, its prompts exist,
    its evaluator prompt lists exactly the checks of its file, and its eval set holds only valid cases of generic
    content: real items, known sources, expected checks among the harness's, nothing from a client run."""

    HOOKS = ("all_ids", "missing_ids", "prepare", "validate", "views", "show", "current", "store", "eval_cases")

    def test_each_harness_is_whole_and_its_eval_set_valid(self):
        import importlib
        import re
        import harness
        registry = harness.load_registry()
        for name, cfg in registry["harnesses"].items():
            module = importlib.import_module(cfg["module"])
            self.assertEqual([h for h in self.HOOKS if not callable(getattr(module, h, None))], [], name)
            for prompt in cfg["prompts"].values():
                self.assertTrue((ROOT / prompt).is_file(), prompt)
            text = (ROOT / cfg["prompts"]["evaluator"]).read_text(encoding="utf-8")
            section = text.split("## The checks", 1)[1].split("\n## ", 1)[0]
            self.assertEqual(re.findall(r"^(\d+)\. \*\*", section, re.M), list(cfg["checks"]), name)
            for const in (cfg["build"], cfg["review_sheet"], cfg["store"]):
                self.assertTrue(hasattr(OPT, const), f"{name}: config.py has no {const}")
            cases_file = OPT.EVALS / cfg["eval_set"] / "cases.json"
            if not cases_file.is_file():
                continue
            raw = cases_file.read_text(encoding="utf-8")
            self.assertNotIn("runs/", raw, f"{name}: the eval set must hold no client run's data")
            items = set(module.all_ids())
            for c in json.loads(raw)["cases"]:
                where = f"{name} case {c['id']}"
                self.assertIn(c["item"], items, where)
                self.assertIn(c["source"], ("accepted", "planted", "human"), where)
                self.assertIn(c["expected"]["verdict"], ("pass", "fail"), where)
                self.assertLessEqual(set(c["expected"]["checks"]), set(cfg["checks"]), where)
