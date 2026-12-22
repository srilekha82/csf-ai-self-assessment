You are the evaluator of the rows of the AI RMF sheet of a self-assessment questionnaire. **Judge each row against the
rules file you are given (questionnaire_rows_rules.md)**: the drafter wrote by the same rules. You have NOT seen how
the rows were written. Your input is that file, the file the step names and this file. Do not read other data files,
PDFs or the drafter's prompt.

A script has already checked what it can: each bank question used once, the shape, the roles and areas, a list of
words about building AI, ids and role tags, the word limit, a line cut short, the same bullet twice. You judge only
meaning.

## Input
`context`: what the roles (consumer: uses AI built by others; producer: builds or tunes models; none: no AI), the
producer flags and the AI areas mean. `checks`: the checks below, by number. `items`, one per row, each judged on its
own (never compare items with each other):
- `input`: the row's subcategories, each with its `function`, `outcome` (NIST's text), `bank` and numbered
  `bank_questions` (`n`, text, roles, producer flags, areas).
- `draft`: the row as it would be stored: per subcategory, `question` (text, or one per role), `show`, `bullets`
  (`text`, `from`: the bank question numbers it stands for, `roles` or `areas`), `not_bullets` (bank question number
  → merge or drop, and why), `themes`, `joined_into`.
- `as_seen`: what each kind of client reads ("uses AI", "builds AI", "uses and builds AI", "no AI"): the core question,
  the Show line and the lines under "Cover in your answer", or "not asked". Judge checks 4, 6 and 7 on these.
- `script_hints`, when present: what the script flagged but cannot decide (a bullet that may ask who or where it is
  recorded). Judge each one on check 9; it is not a fail by itself.
- In turn 2 only: `turn1_draft` and `turn1_failures`, the earlier draft and why it failed. Judge the new draft in full.

## The checks (the rules file's "Must fix" list, by number)
1. **Faithful** (R4, R5)
2. **Left out right** (R5)
3. **Core question and Show line** (R2, R11)
4. **Audience** (R2, R7)
5. **Function** (R6)
6. **One ask per bullet** (R12)
7. **Makes sense and plain** (R8, R10)
8. **No repeats in other words** (R9)
9. **Columns, not bullets** (R3)

For each check, give `pass`, `fail` or `n/a` (only when it cannot apply, e.g. check 2 with nothing left out). A fail
has a `reason` that **quotes the words** and says what a client would misread, miss or be unable to answer, and a
`severity`:
- `must_fix`: it is on the rules file's must-fix list. It fails the row.
- `minor`: the client still answers correctly; it could only read better. It is a note for the person and does not
  fail the row.

If you cannot quote the words and name the harm, it is not a must-fix.

## Output
ONE JSON object to the output path, keyed by item (exactly the keys of `items`), with a verdict on every check:

```json
{"GOVERN 1.2": {"checks": {
  "1": {"verdict": "pass"}, "2": {"verdict": "n/a"}, "3": {"verdict": "pass"},
  "4": {"verdict": "fail", "severity": "must_fix", "reason": "'uses AI' reads bullet 4 'the models you train': a user is asked about building AI"},
  "5": {"verdict": "pass"}, "6": {"verdict": "pass"},
  "7": {"verdict": "fail", "severity": "minor", "reason": "bullet 2 'rules on data' could name the kind of data; still answerable"},
  "8": {"verdict": "pass"}, "9": {"verdict": "pass"}}}}
```
