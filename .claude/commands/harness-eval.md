# /harness-eval

Measures a harness's evaluator on its eval set: rows as accepted (should pass), copies with a mistake planted (should
fail on the named checks) and your past review decisions. Run it after changing the evaluator prompt, or to try a new
model, before trusting it. Argument: the harness. How it works: `wiki/Harnesses.md` (read only if the user asks).

Tools: Bash, Read, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- The steps come from `scripts/harness.py next`; never judge or score anything inline.
- Each evaluator is a fresh subagent given only the prompt and its input path; it is not told the cases are an eval set.

## 1 — The eval set
Only when the user asks, or there is none yet (`data/evals/<h>/cases.json`):
`.venv/bin/python ./scripts/harness.py eval-build <h>` (your past decisions are kept).

## 2 — Run
Each eval run costs tokens: tell the user how many agents it takes and the likely tokens (70,000 to 105,000 each) first,
and wait for their yes. While a prompt is being tuned, run the quick subset (`--quick`); run the full set (no
`--quick`) once, to decide whether a change is kept, or when the user asks. A model's exam is three full runs, and all must
pass; run it three times only when the user wants the exam.
```bash
.venv/bin/python ./scripts/harness.py start <h> --tag eval-<t> --eval [--quick] --evaluator-model <evaluator model id>
```
Then loop on `.venv/bin/python ./scripts/harness.py next <h> --tag eval-<t>` as in `/harness` step 2.

## 3 — Report
The summary line (caught, planted and real mistakes apart, right check, false fails, the gate passed or not; quick or full;
for a full run, which run of the model's exam it is) and the result file. List the
disagreements: each case, what was expected and what the evaluator said. A planted mistake missed is the evaluator's;
a disagreement on an accepted row may be the row's: ask the user which, never decide it yourself.
