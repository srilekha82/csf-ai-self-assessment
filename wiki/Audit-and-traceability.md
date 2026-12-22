# Audit and traceability

Covers: `scripts/audit.py`, `data/ai/bank_build/judgement_log/`

How to find out afterwards what happened, who decided (a script, an agent or a person), and from which inputs.

## The run log
Every script and agent step adds one line to an `audit.jsonl` through one helper, `scripts/audit.py`: who, what, the
inputs and outputs with hashes, and how it ended (`ok`, `rejected`, `error`, or `incomplete` for a step
that crashed or never finished). A client run's log keeps every line. The others keep the latest line of each step, so they do
not grow with every run.

| Log | Where | Committed |
|---|---|---|
| A client run | `runs/<Org>_<date>/audit.jsonl` | No (client data) |
| The CSF bank build | `data/csf/bank_build/audit.jsonl` | No |
| The AI bank build | `data/ai/bank_build/audit.jsonl` | No |
| Data refreshes and freshness checks | `data/audit.jsonl` | No |

## Agent decisions
Everything an agent hands in goes through a recording script (`record_bank.py` for the banks), which keeps
the **latest record** of each kind in `data/ai/bank_build/judgement_log/`: the model, the prompt's hash, the input's hash
and the exact output stored. A new record replaces the one before; git has the earlier ones. Who decided an item is on the
item itself (`decided_by`). A line a person changed in a review sheet carries `decided_by: human`.

## Out of date or not
Each built output records the SHA-256 of the inputs it was built from. `check_freshness.py` compares them with the
files as they are now:
- **current:** built from the files on disk, complete, and accepted where acceptance is needed;
- **stale:** a source, prompt or rule changed since;
- **incomplete:** not every subcategory is there yet, or a mapping row changed after its questions were written;
- **missing:** never built.

A client run checks only the banks' age (`check_bank_age.py`). What a client was asked stays in its run folder: the
rows (`*_rows.json`, each row's `picked`: the bank questions behind it) and a copy of each bank used
(`*_bank_used*.json`). The workbook's hidden Run sheet holds only the run folder's name.
