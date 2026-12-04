"""The client-run picker (pick_questions.py, every framework) gives each client exactly the questions its intake
calls for. Runs intake, scope and the picker (every framework) on the committed banks for typical clients, then checks every pick
with the rules below. The picker is fixed rules, so this is checked here, not in every run.
A data check (it needs the committed banks): run it at the end-to-end step, after a bank rebuild:
    .venv/bin/python -m unittest discover -s tests -p "check_*.py"

CSF:    every subcategory in scope has questions and none outside it; the right question type; GOVERN always asked in
        full; low-confidence questions flagged LOW; a sector question shown once; no blank or repeated questions; every bank question of the
        subcategory, CSET's own CSF 2.0 question first, word for word.
AI RMF: every question is in the bank; each is for a role, producer details and AI areas the organisation has; nothing
        the bank gives this organisation is missing.
External AI: every client gets every question of every reviewed (pass) subcategory of the bank, word for word, with
        its threat and NIST's implementation examples; nothing else.
Rows:   one row per subcategory (CSF: the CSF 2.0 question, the scope's note first among the bullets; AI RMF: every
        picked subcategory in a row, joined ones in their target's, no bullet twice in a client's sheet, the core
        question for the client's role; External AI: one row per reviewed subcategory with its short threat name).
Always:  every client, AI in use or not, gets every shadow AI (invisible_usage) question and the External AI questions.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from config import (AI_BANK_AREAS, AI_QUESTION_BANKS, AI_QUESTIONNAIRE_ROWS, AI_SCOPE_RULES, CSF_CORE,  # noqa: E402
                    run_file)
from pick_questions import ai_client_roles, ai_questions_for  # noqa: E402

CSF_DRAFT = "csf_questions_draft.json"
SHADOW_LABEL = json.loads((REPO / "data/ai/area_client_labels.json").read_text())["short_labels"]["invisible_usage"]
# words about building AI a client who only uses it (or has none) must not see; a vendor training on your data, staff
# training and an agent built from components are fine
BUILD_WORDS = re.compile(r"\b(releases?|retrain\w*|fine-tun\w*|training data|models? you build|your own models?|"
                         r"you build|built or|or built|build or|or build)\b", re.I)
DETAIL_WORDS = {"built_on_existing_model": "built on an existing model", "given_to_others": "given to others"}


def load(path: Path):
    return json.loads(path.read_text()) if path.is_file() else None


def entry_problems(sid: str, questions) -> list[str]:
    """Problems any entry can have: no questions, a blank one, one asked twice."""
    if not isinstance(questions, list) or not questions:
        return [f"{sid}: no questions"]
    texts = [str(q.get("question_text", "")).strip() for q in questions]
    problems = [f"{sid}: a blank question" for t in texts if not t]
    problems += [f"{sid}: question asked twice: {t[:60]!r}" for t in sorted(set(texts)) if t and texts.count(t) > 1]
    return problems


def check_csf(run_dir: Path) -> list[str]:
    draft = load(run_dir / CSF_DRAFT)
    scope = load(run_dir / "csf_scope.json")
    bank = load(run_dir / "csf_question_bank_used.json")
    if draft is None or scope is None or bank is None:
        return ["CSF: csf_questions_draft.json, csf_scope.json and csf_question_bank_used.json must all exist "
                "(run /csf-questionnaire)"]
    expected = {e["subcategory_id"]: e["question_type"] for e in scope if e["question_type"] != "skip"}
    got = {e["subcategory_id"]: e for e in draft}

    problems = [f"CSF {sid}: in scope ({qtype}) but missing" for sid, qtype in expected.items() if sid not in got]
    problems += [f"CSF {sid}: not in scope (or skip) but has questions" for sid in got if sid not in expected]
    for sid, e in got.items():
        if sid not in expected:
            continue
        qtype, questions = e.get("question_type"), e.get("questions")
        problems += [f"CSF {p}" for p in entry_problems(sid, questions)]
        if qtype != expected[sid]:
            problems.append(f"CSF {sid}: question type {qtype}, scope says {expected[sid]}")
        if sid.startswith("GV.") and qtype != "full_discovery":
            problems.append(f"CSF {sid}: GOVERN must be full_discovery, not {qtype}")
        low = next(s for s in scope if s["subcategory_id"] == sid)["confidence"] == "low"
        if qtype == "confirmatory" and low and not str(e.get("confidence_flag", "")).startswith("LOW"):
            problems.append(f"CSF {sid}: confirmatory with low confidence but without the LOW flag")
        if not isinstance(questions, list):
            continue
        candidates = bank["questions"].get(sid, {}).get("candidates", [])
        if candidates and [q.get("cset_question_id") for q in questions] != [c["cset_question_id"] for c in candidates]:
            problems.append(f"CSF {sid}: not every bank question of the subcategory, in the bank's order")
        ids = {c.get("cset_question_id") for c in candidates}
        for q in questions:
            qid = q.get("cset_question_id")
            if qid is None and candidates:
                problems.append(f"CSF {sid}: generic fallback question although the bank has questions for it")
            elif qid is not None and qid not in ids:
                problems.append(f"CSF {sid}: question {qid} is not in the bank for this subcategory")
        own = [c["cset_question_id"] for c in candidates if c.get("cset_set") == "NCSF_V2"]
        if own and own[0] != questions[0].get("cset_question_id"):
            problems.append(f"CSF {sid}: CSET's own CSF 2.0 question ({own[0]}) is not first")
        texts = {c["cset_question_id"]: c["question_text"] for c in candidates}
        problems += [f"CSF {sid}: question {q.get('cset_question_id')} reworded" for q in questions
                     if q.get("cset_question_id") in texts and q["question_text"] != texts[q["cset_question_id"]]]
    return problems


def check_rows(run_dir: Path) -> list[str]:
    """The three sheets' rows against the drafts they come from."""
    problems = []
    scope = {e["subcategory_id"]: e for e in load(run_dir / "csf_scope.json")}
    draft = {e["subcategory_id"]: e for e in load(run_dir / CSF_DRAFT)}
    rows = load(run_dir / "csf_rows.json") or []
    if [r["row_id"] for r in rows] != [e for e in draft]:
        problems.append("CSF rows: not one row per subcategory of the draft, in its order")
    shown = set()   # a sector question shown under an earlier row is not repeated (rows are in CSF order)
    for r in rows:
        sid, qs = r["row_id"], draft.get(r["row_id"], {}).get("questions", [])
        note = scope.get(sid, {}).get("note")
        details = [q["question_text"] for q in qs[1:] if q["question_text"] not in shown]
        shown.update(details)
        want = ([note] if note else []) + details
        if not qs or r["question"] != qs[0]["question_text"] or r["bullets"] != want:
            problems.append(f"CSF row {sid}: the question must be the first bank question and the bullets the note "
                            "and the others")
        if not r["label"] or not r["impact"]:
            problems.append(f"CSF row {sid}: no category or default impact")

    profile = load(run_file(run_dir, "ai_intake"))
    layout = json.loads(AI_QUESTIONNAIRE_ROWS.read_text())
    key = profile["role"] if profile["ai_in_use"] == "some" else "consumer"
    rows = load(run_dir / "ai_rows.json") or []
    in_rows = [s for r in rows for s in r["subcategories"]]
    def shown(e):   # a picked question that is a bullet's source (not merged into another row's bullet)
        texts = [q["question_text"] for q in json.loads((run_dir / f"ai_question_bank_used_{e['bank']}.json")
                                                         .read_text())["subcategories"][e["subcategory_id"]]["questions"]]
        dropped = layout["ai_rmf"].get(e["subcategory_id"], {}).get("not_bullets", {})
        return any(q["question_text"] not in texts or str(texts.index(q["question_text"]) + 1) not in dropped
                   for q in e["questions"])
    picked = [e["subcategory_id"] for b in AI_QUESTION_BANKS for e in load(run_dir / f"ai_questions_draft_{b}.json")
              if shown(e)]
    problems += [f"AI RMF {sid}: picked but in no row" for sid in picked if sid not in in_rows]
    problems += [f"AI RMF {sid}: in two rows" for sid in set(in_rows) if in_rows.count(sid) > 1]
    for r in rows:
        spec = layout["ai_rmf"].get(r["subcategories"][0], {})
        q = spec.get("question")
        want = q[key] if isinstance(q, dict) else q
        if r["label"] == SHADOW_LABEL and spec.get("question_shadow_ai"):
            want = spec["question_shadow_ai"]      # the row reaches the client only through Shadow AI
        if r["question"] != want:
            problems.append(f"AI RMF row {r['row_id']}: not the core question for the client's role ({key})")
        if profile["role"] in (None, "consumer"):   # no AI, unsure, or uses AI only: never words about building it
            for text in [r["question"], *r["bullets"]]:
                if BUILD_WORDS.search(text):
                    problems.append(f"AI RMF row {r['row_id']}: building words for a client who does not build AI: "
                                    f"{BUILD_WORDS.search(text).group(0)!r} in {text[:80]!r}")
        if r["subcategories"][1:] != [s for s, v in layout["ai_rmf"].items()
                                      if v.get("joined_into") == r["subcategories"][0] and s in r["subcategories"]]:
            problems.append(f"AI RMF row {r['row_id']}: joins a subcategory the layout does not join to it")
        if len(set(r["bullets"])) != len(r["bullets"]) or not r["bullets"]:
            problems.append(f"AI RMF row {r['row_id']}: no bullet, or a bullet twice")
    bullets = [b for r in rows for b in r["bullets"]]
    problems += [f"AI RMF: bullet in two rows: {b[:50]!r}" for b in set(bullets) if bullets.count(b) > 1]

    ext = load(run_dir / "external_rows.json") or []
    want = [e["subcategory_id"] for e in load(run_dir / "external_questions_draft.json")]
    if [r["row_id"] for r in ext] != want:
        problems.append("External AI rows: not one row per subcategory of the draft, in its order")
    problems += [f"External AI row {r['row_id']}: not its short threat name" for r in ext
                 if r["label"] != layout["external"][r["row_id"]]["short_name"]]
    return problems


def check_external(run_dir: Path) -> list[str]:
    draft, bank = load(run_dir / "external_questions_draft.json"), load(run_dir / "external_question_bank_used.json")
    if draft is None or bank is None:
        return ["External AI: external_questions_draft.json and external_question_bank_used.json must both exist "
                "(run /ai-questionnaire)"]
    core = {s["subcategory_id"]: s for s in json.loads(CSF_CORE.read_text())["subcategories"]}
    want = {sid: e for sid, e in bank["subcategories"].items() if e.get("questions") and e.get("status") == "pass"}
    got = {e["subcategory_id"]: e for e in draft}
    problems = [f"External AI {sid}: missing" for sid in want if sid not in got]
    problems += [f"External AI {sid}: not a reviewed subcategory of the bank" for sid in got if sid not in want]
    for sid in set(want) & set(got):
        if [q["question_text"] for q in got[sid]["questions"]] != [q["question_text"] for q in want[sid]["questions"]]:
            problems.append(f"External AI {sid}: questions differ from the bank")
        if got[sid].get("threat") != want[sid]["threat"]:
            problems.append(f"External AI {sid}: threat differs from the bank")
        if got[sid].get("evidence_prompt") != "\n".join(core[sid]["implementation_examples"]):
            problems.append(f"External AI {sid}: the fallback Evidence Required is not NIST's implementation examples")
        if [q.get("evidence_prompt") for q in got[sid]["questions"]] != \
                [q.get("evidence_prompt") for q in want[sid]["questions"]]:
            problems.append(f"External AI {sid}: a question's evidence line is not the bank's")
    return problems


def check_ai(run_dir: Path) -> list[str]:
    profile = load(run_file(run_dir, "ai_intake"))
    if profile is None:
        return ["AI: ai_intake_<org>.json is missing (run the intake)"]
    rules = json.loads(AI_SCOPE_RULES.read_text())
    flags = [f for f, v in (profile.get("producer") or {}).items() if v]
    areas = profile["ai_areas"]
    problems = []
    for name in AI_QUESTION_BANKS:
        roles = ai_client_roles(profile, rules, name)
        draft = load(run_dir / f"ai_questions_draft_{name}.json")
        bank = load(run_dir / f"ai_question_bank_used_{name}.json")
        if draft is None or bank is None:
            problems.append(f"AI {name}: ai_questions_draft_{name}.json and ai_question_bank_used_{name}.json must "
                            "both exist (run /ai-questionnaire)")
            continue
        subs = bank["subcategories"]
        got = {e["subcategory_id"]: e for e in draft}
        for sid, e in got.items():
            rec = subs.get(sid)
            if rec is None:
                problems.append(f"AI {name} {sid}: not a subcategory of the {name} bank")
                continue
            problems += [f"AI {name} {p}" for p in entry_problems(sid, e.get("questions"))]
            if e.get("question_type") != "full_discovery":
                problems.append(f"AI {name} {sid}: question type {e.get('question_type')}, must be full_discovery")
            in_bank = {q["question_text"]: q for q in rec["questions"]}
            for q in e.get("questions") or []:
                b = in_bank.get(q.get("question_text"))
                if b is None:
                    problems.append(f"AI {name} {sid}: question not in the bank: {str(q.get('question_text'))[:60]!r}")
                    continue
                if not set(b["roles"]) & set(roles):
                    problems.append(f"AI {name} {sid}: question for {b['roles']}, client is asked as {roles}")
                if not set(b["producer_flags"]) <= set(flags):
                    problems.append(f"AI {name} {sid}: question is for a producer whose model is "
                                    f"{' and '.join(DETAIL_WORDS.get(f, f) for f in b['producer_flags'])}, "
                                    "which this organisation did not say")
                rows = q.get("rows") or []
                if name == "areas":
                    foreign = [r for r in rows if r not in b.get("rows", []) or rec["rows"][r]["area"] not in areas]
                    if not rows or foreign:
                        problems.append(f"AI {name} {sid}: question covers no row, or rows outside the client's AI "
                                        f"areas {foreign}")
                elif rows:
                    problems.append(f"AI {name} {sid}: a foundation question must cover no area rows")
        for sid, rec in subs.items():   # nothing missing: what the bank gives this client is all there
            want = {q["question_text"] for q, _ in ai_questions_for(name, rec, roles, flags, areas)}
            have = {q.get("question_text") for q in (got.get(sid) or {}).get("questions") or []}
            if want - have:
                problems.append(f"AI {name} {sid}: {len(want - have)} question(s) the bank gives this client are missing")
    return problems


def script(name, *args):
    r = subprocess.run([sys.executable, str(REPO / "scripts" / name), *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, f"{name}: " + r.stdout + r.stderr
    return r


# Typical clients: intake answers as menu numbers (see data/common/intake_options.json), and an optional SoA.
CLIENTS = {
    "no_cert_no_ai":   ["--sector", "5", "--certs", "1", "--data-sensitivity", "1", "--ai-in-use", "1"],
    "iso_unsure_ai":   ["--sector", "2", "--certs", "2", "--data-sensitivity", "4", "--ai-in-use", "3"],
    "pci_ai_user":     ["--sector", "1", "--certs", "3", "--data-sensitivity", "4", "--ai-in-use", "2", "--role", "1", "--ai-usage", "1 4",
                        "--ai-components", "1"],
    "iso_pci_builder": ["--sector", "4", "--certs", "2 3", "--data-sensitivity", "3", "--ai-in-use", "2", "--role", "2",
                        "--built-on-existing-model", "1", "--given-to-others", "1", "--ai-components", "3 4"],
    "iso_soa_both":    ["--sector", "3", "--certs", "2", "--data-sensitivity", "4", "--ai-in-use", "2", "--role", "3",
                        "--built-on-existing-model", "2", "--given-to-others", "2", "--ai-usage", "3",
                        "--ai-components", "2"],
}
SOA = [{"control_id": "Annex A Controls: 5.1", "control_id_raw": "5.1", "applicable": True, "applicable_raw": "Yes",
        "exclusion_reason": None, "implemented": True},
       {"control_id": "Annex A Controls: 5.20", "control_id_raw": "5.20", "applicable": False, "applicable_raw": "No",
        "exclusion_reason": None, "implemented": None}]


def make_run(runs: Path, name: str) -> Path:
    script("intake.py", "write", "--org", name, *CLIENTS[name], "--ai-energy", "3", "--date", "2026-11-17", "--runs-dir", runs)
    run = runs / f"{name}_2026-11-17"
    scope = ["compute_scope.py", run]
    if name == "iso_soa_both":
        (run / "soa_parsed.json").write_text(json.dumps(SOA))
    script(*scope)
    script("pick_questions.py", run, "--framework", "csf")
    script("pick_questions.py", run, "--framework", "ai")
    script("pick_questions.py", run, "--framework", "external")
    return run


class Picks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.runs = {name: make_run(cls.tmp / "runs", name) for name in CLIENTS}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_every_client_gets_exactly_its_questions(self):
        for name, run in self.runs.items():
            with self.subTest(client=name):
                self.assertEqual(check_csf(run), [])
                self.assertEqual(check_ai(run), [])
                self.assertEqual(check_external(run), [])
                self.assertEqual(check_rows(run), [])

    def test_the_rows_per_client(self):
        # the sheet sizes the user reviewed (round 3, 2026-12-04): AI RMF rows per typical client; CSF 106 and
        # External AI 12 for everyone. A change here is a change to the client's questionnaire: review it.
        want = {"no_cert_no_ai": 12, "iso_unsure_ai": 28, "pci_ai_user": 62, "iso_pci_builder": 68, "iso_soa_both": 67}
        got = {n: len(load(r / "ai_rows.json")) for n, r in self.runs.items()}
        self.assertEqual(got, want)
        self.assertEqual({n: (len(load(r / "csf_rows.json")), len(load(r / "external_rows.json")))
                          for n, r in self.runs.items()}, {n: (106, 12) for n in self.runs})

    def test_every_client_gets_shadow_ai_and_external_ai(self):
        # every organisation, AI in use or not, gets every shadow AI question and the External AI questions
        def shadow(questions):
            return [q["question_text"] for q in questions if any(r.startswith("invisible_usage|") for r in q.get("rows", []))]
        bank = json.loads(AI_BANK_AREAS.read_text())["subcategories"]
        want = sorted(shadow(q for e in bank.values() for q in e["questions"]))
        self.assertTrue(want, "the areas bank has no shadow AI (invisible_usage) questions")
        for name, run in self.runs.items():
            with self.subTest(client=name):
                areas = json.loads((run / "ai_questions_draft_areas.json").read_text())
                self.assertEqual(sorted(shadow(q for e in areas for q in e["questions"])), want)
                ext = json.loads((run / "external_questions_draft.json").read_text())
                self.assertTrue(ext and all(e["questions"] for e in ext), "no External AI questions")

    def test_the_clients_differ(self):
        # guard against a check that passes on anything: the five clients really get different questionnaires
        sizes = {n: sum(len(e["questions"]) for b in AI_QUESTION_BANKS
                        for e in json.loads((r / f"ai_questions_draft_{b}.json").read_text())) for n, r in self.runs.items()}
        self.assertEqual(len(set(sizes.values())), len(sizes), sizes)
        types = {json.dumps(sorted((e["subcategory_id"], e["question_type"])
                                   for e in json.loads((r / "csf_scope.json").read_text()))) for r in self.runs.values()}
        self.assertGreaterEqual(len(types), 4)

    def test_the_checks_catch_a_wrong_pick(self):
        # the checks themselves must fail on a broken draft
        run = Path(tempfile.mkdtemp()) / self.runs["iso_pci_builder"].name   # the folder name carries the org
        shutil.copytree(self.runs["iso_pci_builder"], run)
        csf = json.loads((run / CSF_DRAFT).read_text())
        csf.pop(0)
        gv = next(e for e in csf if e["subcategory_id"].startswith("GV."))
        gv["question_type"] = "gap"
        (run / CSF_DRAFT).write_text(json.dumps(csf))
        text = "\n".join(check_csf(run))
        self.assertIn("in scope", text)
        self.assertIn("GOVERN must be full_discovery", text)
        ai = json.loads((run / "ai_questions_draft_foundation.json").read_text())
        ai[0]["questions"].pop()
        ai[1]["questions"][0]["question_text"] = "Made-up question?"
        (run / "ai_questions_draft_foundation.json").write_text(json.dumps(ai))
        text = "\n".join(check_ai(run))
        self.assertIn("are missing", text)
        self.assertIn("not in the bank", text)
        ext = json.loads((run / "external_questions_draft.json").read_text())
        ext.append({"subcategory_id": "GV.OC-01", "questions": []})
        (run / "external_questions_draft.json").write_text(json.dumps(ext))
        self.assertIn("not a reviewed subcategory", "\n".join(check_external(run)))
        rows = json.loads((run / "ai_rows.json").read_text())
        rows[1]["bullets"].append(rows[1]["bullets"][0])
        rows.pop(0)
        (run / "ai_rows.json").write_text(json.dumps(rows))
        text = "\n".join(check_rows(run))
        self.assertIn("picked but in no row", text)
        self.assertIn("a bullet twice", text)


if __name__ == "__main__":
    unittest.main()
