"""
Tests a local model on made-up SoAs and answers whose right reading is known, and says whether it passes: how you
choose the model to package.

Why:       models of the same size read very differently, and a wrong reading changes a client's prefill or level. The
           exam asks exactly what a client run asks (the same questions, checks and settings), so its score is what a
           client would get.
Called by: you, from the shell (maintenance; not part of a client run)
Input:     data/evals/soa_read/cases.json, data/evals/answer_read/cases.json (the cases and the pass marks);
           data/common/reading_rules.json, data/common/local_model.json; the model file and the llama.cpp program
Output:    data/evals/<soa_read|answer_read>/results/<model file name>.json (the latest result: scores, every miss,
           speed and memory) and a summary on the screen

Usage: .venv/bin/python ./scripts/model_exam.py [--model FILE] [--server FILE] [--set soa|answers] [--part exam|tune]
                                                [--limit N]

  --model   the model file to test; without it, the one set in local_model.json
  --server  the llama.cpp server program; without it, the one in local_model.json's folder
  --part    exam (default) judges a model. tune is for trying rule wordings: change reading_rules.json on tune, then
            run exam once; a wording fitted to the exam's cases proves nothing. Only exam results are saved
  --limit   only the first N cases of each set, to see that everything works; not saved, and not a result

A result counts for one model file and one version of the rules; both are in the result. Exit 0 when every part asked
passed, 2 when one did not, 1 when the exam could not run.
"""

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from config import DATA_AUDIT, EVALS, QUESTIONNAIRE_LAYOUT, READING_RULES, read_json  # noqa: E402
import audit  # noqa: E402
import local_model as LM  # noqa: E402
import read_soa_model as SM  # noqa: E402
import reading  # noqa: E402

SETS = {"soa": EVALS / "soa_read", "answers": EVALS / "answer_read"}
STATUS = {v[0]: v for v in QUESTIONNAIRE_LAYOUT["status_values"]}


def contains(words: str, wanted: str) -> bool:
    return wanted.casefold() in words.casefold()


# ── The SoA set ─────────────────────────────────────────────────────────────

def soa_plan(case: dict, name: str) -> tuple[list, list]:
    if "text" in case:
        return SM.plan([], case["text"], False, name)
    return SM.plan([(case["id"], [*[[x] for x in case["above"]], case["head"], *case["rows"]])], [], False, name)


def judge_soa(cases: list, plans: list, replies: dict) -> tuple[dict, list]:
    """({right, wrong}: shares of the attributes judged; the misses). wrong: given to the wrong attribute, or words
    that are not the ones expected; the rest of what is not right is left out, which the client is told."""
    judged = right = wrong = 0
    misses = []

    def count(case, what, want, got):
        nonlocal judged, right, wrong
        judged += 1
        if got == want or want and got and contains(got, want):
            right += 1
            return
        wrong += got is not None
        misses.append({"case": case["id"], "what": what, "expected": want, "read": got})

    for case, (tables, texts) in zip(cases, plans):
        for table, questions in tables:
            for c, q in questions.items():
                count(case, table.head(c) or f"column {c + 1}", case["holds"][c], reading.column_reply(replies.get(q["id"])))
        by_control = {SM.short(cid).removeprefix("A."): reading.passage_reply(replies.get(q["id"]), passage)
                      for cid, passage, q in texts}
        for control, says in case.get("says", {}).items():
            for attribute, want in says.items():
                count(case, f"{control} {attribute}", want, by_control.get(control, {}).get(attribute))
    return {"judged": judged, "right": right / judged, "wrong": wrong / judged}, misses


def run_soa(model, cases: list, name: str) -> tuple[dict, list, int]:
    plans = [soa_plan(c, name) for c in cases]
    questions = [q for tables, texts in plans for q in [*(q for _, qs in tables for q in qs.values()), *(q for *_, q in texts)]]
    scores, misses = judge_soa(cases, plans, LM.ask_all(model, questions))
    return scores, misses, len(questions)


# ── The answers set ─────────────────────────────────────────────────────────

def judge_answers(cases: list, named: list, agree: list) -> tuple[dict, list]:
    """named_right: the kinds of proof read right; agree_caught: disagreements found, as the right kind; agree_false:
    good answers called a disagreement."""
    right = caught = false = 0
    misses = []
    bad = [c for c in cases if c["agree"] != "agree"]
    for c, n, d in zip(cases, named, agree):
        kinds = {k: bool(n[k]) for k in ("written", "record")}
        want = {k: bool(c[k]) for k in ("written", "record")}
        right += kinds == want
        said = d["answer"] if d else "agree"
        caught += c["agree"] != "agree" and said == c["agree"]
        false += c["agree"] == "agree" and said != "agree"
        if kinds != want or said != c["agree"]:
            misses.append({"case": c["id"], "note": c["note"], "evidence": c["evidence"],
                           "expected": {**{k: c[k] for k in want}, "agree": c["agree"]},
                           "read": {**n, "agree": said, "words": d["words"] if d else ""}})
    return {"judged": len(cases), "named_right": right / len(cases),
            "agree_caught": caught / len(bad) if bad else 1.0,
            "agree_false": false / (len(cases) - len(bad)) if len(cases) > len(bad) else 0.0}, misses


def run_answers(model, cases: list, name: str) -> tuple[dict, list, int]:
    texts = [reading.typed(c, []) for c in cases]
    named = [reading.named_question(n, e, name) for n, e in texts]
    agree = [reading.agree_question(STATUS[str(c["status"])], n, e, name) for c, (n, e) in zip(cases, texts)]
    questions = [q for pair in zip(named, agree) for q in pair]
    replies = LM.ask_all(model, [*named, *agree])
    scores, misses = judge_answers(cases, [reading.named_reply(replies[q["id"]], *t) for q, t in zip(named, texts)],
                                   [reading.agree_reply(replies[q["id"]], *t) for q, t in zip(agree, texts)])
    return scores, misses, len(questions)


# ── The result ──────────────────────────────────────────────────────────────

AT_MOST = ("wrong", "agree_false")      # the marks that are a limit; the others must be reached


def marks(scores: dict, pass_marks: dict) -> dict:
    """{mark: passed}"""
    return {k: scores[k] <= limit if k in AT_MOST else scores[k] >= limit for k, limit in pass_marks.items()}


def peak_memory_gb(pid: int) -> float | None:
    """The program's highest memory use on Linux, what it uses now on a Mac, else None (not measured)."""
    try:
        m = re.search(r"VmHWM:\s+(\d+) kB", Path(f"/proc/{pid}/status").read_text())
        kb = int(m.group(1)) if m else 0
    except OSError:
        try:
            kb = int(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout or 0)
        except (OSError, ValueError):
            kb = 0
    return round(kb / 1024 ** 2, 1) if kb else None


def main():
    ap = argparse.ArgumentParser(description="Test a local model on made-up SoAs and answers, and say whether it passes.")
    ap.add_argument("--model", type=Path, help="the model file (GGUF); default: the one set in local_model.json")
    ap.add_argument("--server", type=Path, help="the llama.cpp server program; default: in local_model.json's folder")
    ap.add_argument("--set", choices=list(SETS), help="only this set")
    ap.add_argument("--part", choices=["exam", "tune"], default="exam")
    ap.add_argument("--limit", type=int, help="only the first N cases of each set (a try, not a result)")
    args = ap.parse_args()
    ev = audit.begin(DATA_AUDIT, "model_exam", {k: str(v) for k, v in vars(args).items() if v is not None})
    cfg, outputs, passed = LM.settings(), [], True
    try:
        with LM.Model(cfg, args.model, args.server) as model:
            name = model.model.name
            for key in [args.set] if args.set else SETS:
                data = read_json(SETS[key] / "cases.json")
                cases = [c for c in data["cases"] if c["part"] == args.part][:args.limit]
                started = time.monotonic()
                scores, misses, asked = {"soa": run_soa, "answers": run_answers}[key](model, cases, name)
                seconds = (time.monotonic() - started) / asked
                ok = marks(scores, data["pass_marks"])
                passed = passed and all(ok.values())
                memory = peak_memory_gb(model.process.pid)
                print(f"\n{name}: {key}, {args.part} part, {len(cases)} cases")
                for k, limit in data["pass_marks"].items():
                    print(f"  {k:<13} {scores[k]:>6.1%}   {'at most ' if k in AT_MOST else 'at least'} {limit:.0%}   "
                          f"{'pass' if ok[k] else 'FAIL'}")
                print(f"  {seconds:.1f} s a question, " + (f"{memory} GB of memory" if memory else "memory not measured"))
                for m in misses[:None if args.part == "tune" else 0]:
                    print(f"  missed {m}")
                if args.part == "exam" and not args.limit:
                    outputs.append(audit.latest_record(SETS[key] / "results", name, {
                        "model": name, "model_sha256": [LM.file_sha(p) for p in LM.model_files(model.model)],
                        "rules_sha": audit.sha(READING_RULES), "cases_sha": audit.sha(SETS[key] / "cases.json"),
                        "scores": scores, "passed": ok, "seconds_a_question": round(seconds, 2), "memory_gb": memory,
                        "misses": misses}))
    except LM.ModelError as e:
        ev.fail(f"[model_exam] ERROR: {e}")
    detail = f"{name}: " + ("passed" if passed else "not passed") + (" (a try, not a result)" if args.limit else "")
    ev.finish(outputs=outputs, detail=detail)
    print(f"\n[model_exam] {detail}." + (f" Every miss: {', '.join(str(p) for p in outputs)}" if outputs else ""))
    sys.exit(0 if passed else 2)


if __name__ == "__main__":
    main()
