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
Rows:   one row per subcategory (CSF: the CSF 2.0 question, the sector's other CSET questions as bullets; AI RMF: every
        picked subcategory in a row, joined ones in their target's, no bullet twice in a client's sheet, the core
        question for the client's role; External AI: one row per reviewed subcategory with its short threat name).
Always:  every client, AI in use or not, gets every shadow AI (invisible_usage) question and the External AI questions.
Kinds:   the written questionnaire's row kinds per sheet are pinned per client, its required items stay within the
        limit (questionnaire_layout.json row_kinds), and CSET's CSF 2.0 question is on every CSF line.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
from config import (AI_BANK_AREAS, AI_QUESTION_BANKS, AI_QUESTIONNAIRE_ROWS, AI_SCOPE_RULES,  # noqa: E402
                    CSF_FUNCTION_ORDER, run_file)
from pick_questions import ai_client_roles, ai_questions_for, ai_row_key  # noqa: E402
import write_questionnaire as W  # noqa: E402
import openpyxl  # noqa: E402

SHADOW_LABEL = json.loads((REPO / "data/ai/area_client_labels.json").read_text(encoding="utf-8"))["short_labels"]["invisible_usage"]
# words about building AI a client who only uses it (or has none) must not see; a vendor training on your data, staff
# training and an agent built from components are fine (one copy: data/harnesses/questionnaire_rows.json, rows_harness.py)
from rows_harness import BUILD_WORDS  # noqa: E402
DETAIL_WORDS = {"built_on_existing_model": "built on an existing model", "given_to_others": "given to others"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def bank_question(bank: dict, ref: dict):
    """The bank question a row's picked reference names (None if the bank has no such question)."""
    questions = (bank.get(ref["subcategory"]) or {}).get("questions") or []
    n = ref.get("question")
    return questions[n - 1] if isinstance(n, int) and 1 <= n <= len(questions) else None


def check_csf(run_dir: Path) -> list[str]:
    rows, scope, bank = (load(run_file(run_dir, k)) for k in ("csf_rows", "csf_scope", "csf_question_bank_used"))
    if rows is None or scope is None or bank is None:
        return ["CSF: csf_rows.json, csf_scope.json and csf_question_bank_used.json must all exist "
                "(run /csf-questionnaire)"]
    expected = {e["subcategory_id"]: e["question_type"] for e in scope if e["question_type"] != "skip"}
    got = {r["row_id"]: r for r in rows}
    problems = [f"CSF {sid}: in scope ({qtype}) but missing" for sid, qtype in expected.items() if sid not in got]
    problems += [f"CSF {sid}: not in scope (or skip) but has a row" for sid in got if sid not in expected]
    if [r["row_id"] for r in rows] != sorted(got, key=lambda s: (CSF_FUNCTION_ORDER.get(s.split(".")[0], 99), s)):
        problems.append("CSF rows: not in CSF order")
    shown = set()   # a sector question shown under an earlier row is not repeated (rows are in CSF order)
    for r in rows:
        sid, qtype = r["row_id"], r.get("question_type")
        if sid not in expected:
            continue
        if not str(r.get("question", "")).strip():
            problems.append(f"CSF {sid}: a blank question")
        if qtype != expected[sid]:
            problems.append(f"CSF {sid}: question type {qtype}, scope says {expected[sid]}")
        if sid.startswith("GV.") and qtype != "full_discovery":
            problems.append(f"CSF {sid}: GOVERN must be full_discovery, not {qtype}")
        low = next(s for s in scope if s["subcategory_id"] == sid)["confidence"] == "low"
        if qtype == "confirmatory" and low and not str(r.get("confidence", "")).startswith("LOW"):
            problems.append(f"CSF {sid}: confirmatory with low confidence but without the LOW flag")
        candidates = bank["questions"].get(sid, {}).get("candidates", [])
        if [p.get("question") for p in r.get("picked", [])] != list(range(1, len(candidates) + 1)) or \
                any(p.get("subcategory") != sid for p in r.get("picked", [])):
            problems.append(f"CSF {sid}: not every bank question of the subcategory, in the bank's order")
            continue
        if not candidates:
            continue
        own = [c["cset_question_id"] for c in candidates if c.get("cset_set") == "NCSF_V2"]
        if own and own[0] != candidates[0]["cset_question_id"]:
            problems.append(f"CSF {sid}: CSET's own CSF 2.0 question ({own[0]}) is not first")
        texts = [c["question_text"] for c in candidates]
        details = [t for t in texts[1:] if t not in shown]
        shown.update(details)
        if r["question"] != texts[0] or r["bullets"] != details:
            problems.append(f"CSF {sid}: the question must be the first bank question and the bullets the others, "
                            "word for word")
        if not r["label"]:
            problems.append(f"CSF row {sid}: no category")
    return problems


def check_rows(run_dir: Path) -> list[str]:
    """The AI RMF and External AI rows against the layout (questionnaire_rows.json)."""
    problems = []
    profile = load(run_file(run_dir, "ai_intake"))
    layout = json.loads(AI_QUESTIONNAIRE_ROWS.read_text(encoding="utf-8"))
    rows = load(run_dir / "ai_rows.json") or []
    in_rows = [s for r in rows for s in r["subcategories"]]
    problems += [f"AI RMF {sid}: in two rows" for sid in set(in_rows) if in_rows.count(sid) > 1]
    for r in rows:
        problems += [f"AI RMF row {r['row_id']}: picks a question of {p['subcategory']}, not one of its subcategories"
                     for p in r["picked"] if p["subcategory"] not in r["subcategories"]]
        spec = layout["ai_rmf"].get(r["subcategories"][0], {})
        q, key = spec.get("question"), ai_row_key(profile, spec)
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
    if [r["row_id"] for r in ext] != sorted((r["row_id"] for r in ext),
                                            key=lambda s: (CSF_FUNCTION_ORDER.get(s.split(".")[0], 99), s)):
        problems.append("External AI rows: not in CSF order")
    problems += [f"External AI row {r['row_id']}: not its short threat name" for r in ext
                 if r["row_id"] in layout["external"] and r["label"] != layout["external"][r["row_id"]]["short_name"]]
    return problems


def check_external(run_dir: Path) -> list[str]:
    rows, bank = load(run_dir / "external_rows.json"), load(run_dir / "external_question_bank_used.json")
    if rows is None or bank is None:
        return ["External AI: external_rows.json and external_question_bank_used.json must both exist "
                "(run /ai-questionnaire)"]
    want = {sid: e for sid, e in bank["subcategories"].items() if e.get("questions") and e.get("status") == "pass"}
    got = {r["row_id"]: r for r in rows}
    problems = [f"External AI {sid}: missing" for sid in want if sid not in got]
    problems += [f"External AI {sid}: not a reviewed subcategory of the bank" for sid in got if sid not in want]
    for sid in set(want) & set(got):
        if got[sid]["picked"] != [{"subcategory": sid, "question": n} for n in range(1, len(want[sid]["questions"]) + 1)]:
            problems.append(f"External AI {sid}: not every question of the bank")
        if got[sid].get("threat") != want[sid]["threat"]:
            problems.append(f"External AI {sid}: threat differs from the bank")
        if not str(got[sid].get("question", "")).strip():
            problems.append(f"External AI {sid}: a blank question")
    return problems


def check_ai(run_dir: Path) -> list[str]:
    """Every bank question the rows stand for is one this client gets, and nothing it gets is missing."""
    profile = load(run_file(run_dir, "ai_intake"))
    if profile is None:
        return ["AI: ai_intake_<org>.json is missing (run the intake)"]
    rows = load(run_dir / "ai_rows.json")
    if rows is None:
        return ["AI: ai_rows.json is missing (run /ai-questionnaire)"]
    rules = json.loads(AI_SCOPE_RULES.read_text(encoding="utf-8"))
    layout = json.loads(AI_QUESTIONNAIRE_ROWS.read_text(encoding="utf-8"))["ai_rmf"]
    flags = [f for f, v in (profile.get("producer") or {}).items() if v]
    areas = profile["ai_areas"]
    problems = []
    refs = [p for r in rows for p in r["picked"]]
    for name in AI_QUESTION_BANKS:
        roles = ai_client_roles(profile, rules, name)
        bank = load(run_file(run_dir, "ai_question_bank_used", bank=name))
        if bank is None:
            problems.append(f"AI {name}: ai_question_bank_used_{name}.json must exist (run /ai-questionnaire)")
            continue
        subs = bank["subcategories"]
        mine = [p for p in refs if p.get("bank") == name]
        have = [(p["subcategory"], p["question"]) for p in mine]
        problems += [f"AI {name} {sid}: question {n} picked twice" for sid, n in set(have) if have.count((sid, n)) > 1]
        for p in mine:
            sid, b = p["subcategory"], bank_question(subs, p)
            if b is None:
                problems.append(f"AI {name} {sid}: question {p.get('question')} not in the bank")
                continue
            if not set(b["roles"]) & set(roles):
                problems.append(f"AI {name} {sid}: question for {b['roles']}, client is asked as {roles}")
            if not set(b["producer_flags"]) <= set(flags):
                problems.append(f"AI {name} {sid}: question is for a producer whose model is "
                                f"{' and '.join(DETAIL_WORDS.get(f, f) for f in b['producer_flags'])}, "
                                "which this organisation did not say")
            covered = p.get("rows") or []
            if name == "areas":
                foreign = [r for r in covered if r not in b.get("rows", []) or subs[sid]["rows"][r]["area"] not in areas]
                if not covered or foreign:
                    problems.append(f"AI {name} {sid}: question covers no row, or rows outside the client's AI "
                                    f"areas {foreign}")
            elif covered:
                problems.append(f"AI {name} {sid}: a foundation question must cover no area rows")
        for sid, rec in subs.items():   # nothing missing: what the bank gives this client is all there
            want = {rec["questions"].index(q) + 1 for q, _ in ai_questions_for(name, rec, roles, flags, areas)}
            dropped = {int(n) for n in layout.get(sid, {}).get("not_bullets", {})}   # merged into another bullet
            missing = want - {n for s, n in have if s == sid} - dropped
            if missing:
                problems.append(f"AI {name} {sid}: {len(missing)} question(s) the bank gives this client are missing")
    return problems


def script(name, *args):
    r = subprocess.run([sys.executable, str(REPO / "scripts" / name), *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, f"{name}: " + r.stdout + r.stderr
    return r


# Typical clients: intake answers as menu numbers (see data/common/intake_options.json).
CLIENTS = {
    "no_cert_no_ai":   ["--sector", "5", "--certs", "1", "--data-sensitivity", "1", "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--ai-in-use", "1"],
    "iso_unsure_ai":   ["--sector", "2", "--certs", "2", "--data-sensitivity", "4", "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--ai-in-use", "3"],
    "pci_ai_user":     ["--sector", "1", "--certs", "3", "--data-sensitivity", "4", "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--ai-in-use", "2", "--role", "1", "--ai-usage", "1 4",
                        "--ai-components", "1"],
    "iso_pci_builder": ["--sector", "4", "--certs", "2 3", "--data-sensitivity", "3", "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--ai-in-use", "2", "--role", "2",
                        "--built-on-existing-model", "1", "--given-to-others", "1", "--ai-components", "3 4"],
    "iso_ai_both":     ["--sector", "3", "--certs", "2", "--data-sensitivity", "4", "--business-criticality", "3", "--people-harm", "3", "--supplier-reliance", "1", "--physical-equipment", "2", "--ai-in-use", "2", "--role", "3",
                        "--built-on-existing-model", "2", "--given-to-others", "2", "--ai-usage", "3",
                        "--ai-components", "2"],
}
def make_run(runs: Path, name: str) -> Path:
    script("intake.py", "write", "--org", name, *CLIENTS[name], "--ai-energy", "3", "--date", "2026-11-17", "--runs-dir", runs)
    run = runs / f"{name}_2026-11-17"
    script("priority_intake.py", run)
    script("compute_scope.py", run)
    for fw, rows in (("csf", "csf_rows"), ("ai", "ai_rows"), ("external", "external_rows")):
        script("pick_questions.py", run, "--framework", fw)
        script("write_questionnaire.py", run_file(run, rows), run_file(run, "questionnaire"), "--framework", fw)
    return run


def sheet_lines(run: Path) -> dict:
    """{sheet: [(row kind label, row id, question)]} of the written questionnaire."""
    wb = openpyxl.load_workbook(run_file(run, "questionnaire"), read_only=True)
    out = {}
    for spec in W.FRAMEWORKS.values():
        rows = list(wb[spec["sheet"]].iter_rows(min_row=W.HEADER_ROW, values_only=True))
        col = {h: i for i, h in enumerate(rows[0])}
        out[spec["sheet"]] = [(r[col[W.COL["kind"]]], r[0], r[col["Question"]]) for r in rows[1:] if r[0]]
    return out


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
        # the sheet sizes the user reviewed : AI RMF rows per typical client; CSF 106 and
        # External AI 12 for everyone. A change here is a change to the client's questionnaire: review it.
        want = {"no_cert_no_ai": 13, "iso_unsure_ai": 29, "pci_ai_user": 62, "iso_pci_builder": 68, "iso_ai_both": 67}
        got = {n: len(load(r / "ai_rows.json")) for n, r in self.runs.items()}
        self.assertEqual(got, want)
        self.assertEqual({n: (len(load(r / "csf_rows.json")), len(load(r / "external_rows.json")))
                          for n, r in self.runs.items()}, {n: (106, 12) for n in self.runs})

    def test_the_row_kinds_per_client(self):
        # questionnaire for one session (design section 3): High and Critical outcomes are full rows; three or more
        # Low or Medium outcomes of a category are a category row with quick lines, fewer are short rows. A change
        # here is a change to the client's questionnaire: review it.
        S = {fw: spec["sheet"] for fw, spec in W.FRAMEWORKS.items()}
        want = {   # {sheet: (full, short, category rows, quick lines)}; External AI: 12 rows, all full
            "no_cert_no_ai":   {"csf": (28, 7, 13, 71), "ai": (3, 7, 1, 3)},
            "iso_unsure_ai":   {"csf": (31, 7, 12, 68), "ai": (5, 15, 1, 9)},
            "pci_ai_user":     {"csf": (32, 7, 12, 67), "ai": (8, 18, 8, 36)},
            "iso_pci_builder": {"csf": (32, 7, 12, 67), "ai": (9, 16, 9, 43)},
            "iso_ai_both":     {"csf": (32, 7, 12, 67), "ai": (9, 16, 9, 42)},
        }
        labels = [W.KIND_LABEL[k] for k in ("full", "short", "header", "quick")]
        for name, run in self.runs.items():
            with self.subTest(client=name):
                lines = sheet_lines(run)
                got = {fw: tuple(sum(k == label for k, _, _ in lines[S[fw]]) for label in labels) for fw in ("csf", "ai")}
                self.assertEqual(got, want[name])
                self.assertEqual([k for k, _, _ in lines[S["external"]]], [W.KIND_LABEL["external"]] * 12)

    def test_required_items_within_the_limit(self):
        # each typical client's questionnaire fits one session: required items (full, category, short and External
        # AI rows) at most the limit in questionnaire_layout.json row_kinds
        limit = W.KINDS["max_required_items"]
        got = {n: W.required_items(openpyxl.load_workbook(run_file(r, "questionnaire"))) for n, r in self.runs.items()}
        self.assertEqual(got, {"no_cert_no_ai": 71, "iso_unsure_ai": 83, "pci_ai_user": 97, "iso_pci_builder": 97,
                               "iso_ai_both": 97})
        self.assertEqual([n for n, k in got.items() if k > limit], [], f"over the limit of {limit}")

    def test_the_csf_question_on_every_csf_line(self):
        # CSET's CSF 2.0 question stays on every CSF line, quick lines included; a category row asks "overall"
        sheet = W.FRAMEWORKS["csf"]["sheet"]
        for name, run in self.runs.items():
            with self.subTest(client=name):
                want = {r["row_id"]: r["question"] for r in load(run_file(run, "csf_rows"))}
                lines = [(k, i, q) for k, i, q in sheet_lines(run)[sheet] if k != W.KIND_LABEL["header"]]
                self.assertEqual({i: q for _, i, q in lines}, want)

    def test_every_client_gets_shadow_ai_and_external_ai(self):
        # every organisation, AI in use or not, gets every shadow AI question and the External AI questions
        bank = json.loads(AI_BANK_AREAS.read_text(encoding="utf-8"))["subcategories"]
        want = sorted((sid, n) for sid, e in bank.items() for n, q in enumerate(e["questions"], 1)
                      if any(r.startswith("invisible_usage|") for r in q.get("rows", [])))
        self.assertTrue(want, "the areas bank has no shadow AI (invisible_usage) questions")
        for name, run in self.runs.items():
            with self.subTest(client=name):
                picked = sorted((p["subcategory"], p["question"]) for r in load(run / "ai_rows.json")
                                for p in r["picked"] if any(x.startswith("invisible_usage|") for x in p["rows"]))
                merged = {(sid, int(n)) for sid, spec in json.loads(AI_QUESTIONNAIRE_ROWS.read_text(encoding="utf-8"))["ai_rmf"].items()
                          for n in spec.get("not_bullets", {})}   # asked through another row's bullet
                self.assertEqual([p for p in picked if p not in merged], [w for w in want if w not in merged])
                ext = load(run / "external_rows.json")
                self.assertTrue(ext and all(r["picked"] for r in ext), "no External AI questions")
                pointed = {s: n for r in load(run / "csf_rows.json") for s, n in r["ai_threats"].items()}
                csf_ids = {s for r in load(run / "csf_rows.json") for s in r["subcategories"]}
                self.assertEqual(pointed, {r["row_id"]: r["label"] for r in ext if r["row_id"] in csf_ids})
                more = {s for r in load(run / "csf_rows.json") for s in r["ai_matters_more"]}
                self.assertEqual(more, set(pointed))   # each one says why the outcome matters more

    def test_the_clients_differ(self):
        # guard against a check that passes on anything: the five clients really get different questionnaires
        sizes = {n: sum(len(row["picked"]) for row in load(r / "ai_rows.json")) for n, r in self.runs.items()}
        self.assertEqual(len(set(sizes.values())), len(sizes), sizes)
        types = {json.dumps(sorted((e["subcategory_id"], e["question_type"])
                                   for e in json.loads((r / "csf_scope.json").read_text(encoding="utf-8")))) for r in self.runs.values()}
        # CSF scope by certification only (no SoA in Stage 1): none, PCI DSS, ISO 27001; ISO + PCI gives PCI's types
        # (the most demanding type wins)
        self.assertGreaterEqual(len(types), 3)

    def test_the_checks_catch_a_wrong_pick(self):
        # the checks themselves must fail on broken rows
        run = Path(tempfile.mkdtemp()) / self.runs["iso_pci_builder"].name   # the folder name carries the org
        shutil.copytree(self.runs["iso_pci_builder"], run)
        csf = load(run / "csf_rows.json")
        csf.pop(0)
        gv = next(r for r in csf if r["row_id"].startswith("GV."))
        gv["question_type"] = "gap"
        (run / "csf_rows.json").write_text(json.dumps(csf), encoding="utf-8")
        text = "\n".join(check_csf(run))
        self.assertIn("in scope", text)
        self.assertIn("GOVERN must be full_discovery", text)
        ai = load(run / "ai_rows.json")
        foundation = [r for r in ai if r["picked"] and r["picked"][0]["bank"] == "foundation"]
        foundation[0]["picked"].pop()
        foundation[1]["picked"][0]["question"] = 99
        ai[1]["bullets"].append(ai[1]["bullets"][0])
        (run / "ai_rows.json").write_text(json.dumps(ai), encoding="utf-8")
        text = "\n".join(check_ai(run))
        self.assertIn("are missing", text)
        self.assertIn("not in the bank", text)
        self.assertIn("a bullet twice", "\n".join(check_rows(run)))
        ext = load(run / "external_rows.json")
        ext.append({**ext[0], "row_id": "GV.OC-01"})
        (run / "external_rows.json").write_text(json.dumps(ext), encoding="utf-8")
        self.assertIn("not a reviewed subcategory", "\n".join(check_external(run)))


if __name__ == "__main__":
    unittest.main()
