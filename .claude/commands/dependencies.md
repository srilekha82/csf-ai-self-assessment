# /dependencies

Drafts the roadmap's dependency tree for one framework (csf or ai_rmf), for you to review and accept (rarely redone).
How it works: `wiki/Roadmap-dependencies.md` (read only if the user asks).

Tools: Bash, Read, Write, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- Agents hand every result in through `scripts/record_dependencies.py record`; never parse, validate or store anything
  inline.
- Pass subagents paths, not content. The drafter and the evaluator are fresh subagents; the evaluator never sees the
  drafter's prompt.
- Temporary files go in `data/common/dependency_build/work/`; delete that folder at the end.
- **The review sheet** (`data/common/authoring/dependencies.xlsx`): when the user says it is saved, run
  `.venv/bin/python ./scripts/sheet_io.py import dependencies` and show what it reports. Never edit the sheet or the
  JSON behind it yourself.

## 1 — Draft framework `<f>`
1. `.venv/bin/python ./scripts/record_dependencies.py input <f>` → `data/common/dependency_build/work/input_<f>.json`. It
   names any source not held (the NIST AI 100-1 or CSWP 29 PDF): say so; links that need it are own judgement until
   it is added.
2. **Drafter:** `prompts/dependency_drafter.md` with the input → `work/links_<f>.json`.
3. **Evaluator:** `prompts/dependency_evaluator.md` with the input and the draft → `work/eval_<f>.json`.
4. Record it:
   ```bash
   .venv/bin/python ./scripts/record_dependencies.py record <f> data/common/dependency_build/work/links_<f>.json \
       --evaluation data/common/dependency_build/work/eval_<f>.json \
       --model <drafter model id> --session "evaluator=<model id>"
   ```
   It rejects the whole file on any problem; otherwise it keeps a write-once judgement record, writes the draft and exports the review sheet. If it refuses to overwrite the sheet, ask the user whether the
   sheet is finished, import it, then record again.

Then **stop**. Show the summary line (links, missing, for review), the links per level, strength and basis, and point
the user to `data/common/authoring/dependencies.xlsx`.

## 2 — Accept
When the user says the review is done: import the sheet, then
`.venv/bin/python ./scripts/record_dependencies.py check --draft` and
`.venv/bin/python ./scripts/record_dependencies.py accept` (it refuses while a check fails or a link is not pass).
Show its summary line. The next `/report` uses the tree.
