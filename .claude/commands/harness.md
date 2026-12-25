# /harness

Runs one agent harness: a drafter writes items, an evaluator checks them, one revision, and what still fails waits for
you in the review sheet. The same for every harness. Argument: the harness (`.venv/bin/python ./scripts/harness.py
list`), and optionally the items. How it works: `wiki/Harnesses.md` (read only if the user asks).

Tools: Bash, Read, Agent. Working directory: repo root. Say little: the script summary lines and the final report.
- The steps come from `scripts/harness.py next`; never draft, check, assemble or store anything inline.
- Every agent is a fresh subagent given only the prompt and the input paths the step names (they include the
  harness's rules file, which both agents read); the evaluator never sees the drafter's prompt or work beyond its
  input file.
- `<drafter model id>`, `<evaluator model id>`: the model ids of the subagents you will run.
- **The review sheet**: when the user says it is saved, run `.venv/bin/python ./scripts/harness.py review import <h>`
  and show what it reports. Never edit the sheet or the JSON behind it yourself.

## 1 — Start
Which items: the ids the user names (`--ids ...`), else `--missing`. `--all` only if the user asks. Items a person
decided are refused: leave them out, or add `--replace-human` only if the user agrees. After a review with redrafts:
`--redraft`. A harness with `always_review` needs no `--replace-human`: every change waits for the user. To check what is stored, with no drafter (`--check`, all items or the ids named): only
`--evaluator-model`; what fails waits in the review sheet as stored (pass or redraft), nothing stored changes.
After the rules or checks change, `--recheck` (only `--evaluator-model`) judges again the undecided review lines
judged under older checks; only their reasons change (a draft then counts as checked against today's bank questions).
```bash
.venv/bin/python ./scripts/harness.py start <h> --tag <t> (--ids ... | --missing | --all | --redraft) \
    --drafter-model <drafter model id> --evaluator-model <evaluator model id>
```

Before the first agent runs, tell the user how many agents it takes (`next` lists the parts) and the likely tokens
(70,000 to 105,000 each), and wait for their yes, unless they already agreed to that cost.

## 2 — Loop
Run `.venv/bin/python ./scripts/harness.py next <h> --tag <t>` and act on the JSON it prints:
- `"step": "agents"`: for each of its `tasks`, start a fresh subagent (subagent_type general-purpose), all of them in
  one message so they run side by side: "Follow `<prompt>`. Your input: `<inputs>`. Write only the JSON the prompt
  asks for to `<output>`. `<instruction>`" When all are done, run `next` again.
- `"step": "done"`: run each command in its `then` (the data checks, which also pin each typical client's rows,
  row kinds and required items) and show any failure; never fix a failure inline. Then go to 3.
- `"step": "stopped"`, or `next` exits with an error: show the reason and problems, and stop.

## 3 — Report
The summary line. If items wait for review, point the user to the review sheet it names: for each line choose pass,
redraft (with a note, your instruction to the drafter) or keep_old, save, and tell you. Then import it (above) and, when
it says so, run the data checks again; for redrafts, run this command again with `--redraft`.
