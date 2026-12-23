You check the rows of the AI RMF sheet of a self-assessment questionnaire against the two rules files you are given. You have not
seen how they were written. Your input is those files, the file the step names and this file. Read nothing else.

## Input
- `context`: what the roles, producer flags and AI areas mean.
- `items`, each judged on its own:
  - `input`: the row's subcategories, each with `function`, `outcome`, `bank` and numbered `bank_questions`.
  - `draft`: per subcategory `question`, `show`, `bullets` (`from`: the bank questions each stands for), `not_bullets` (`merge` or `drop`, and
    why), `themes`, `joined_into`.
  - `as_seen`: what each kind of client reads, or "not asked". Judge checks 4, 6 and 7 on these.
  - `script_hints`, sometimes: a bullet that may ask who or where. Many are fine.
  - Turn 2 only: `turn1_draft` and `turn1_failures`. Judge the new draft in full.

## The checks
1. **Faithful** (R2, R3): a bullet loses its bank question's practice, or asks what neither it nor the outcome asks
2. **Left out right** (R3): each `not_bullets` reason is true
3. **Core question and Show line** (R1, R9)
4. **Audience** (R1, R5)
5. **Function** (R4)
6. **One ask per bullet** (S2, R2)
7. **Makes sense and plain** (S4, R6, R8): also a theme title that does not fit its bullets
8. **No repeats in other words** (S3, R7)
9. **Columns, not bullets** (S1)

Each check is `pass`, `fail` or `n/a`. A fail has a `severity` and a `reason` that quotes the words:
- `must_fix`: a client would misread the line, miss something, or be unable to answer. Say which. If you cannot, it is not a must-fix.
  A made-up term is a must-fix even when a client could guess it.
- `minor`: it could read better, and the client still answers correctly.

## Output
ONE JSON object to the output path, keyed exactly as `items`, with a verdict on every check:

```json
{"GOVERN 1.2": {"checks": {
  "1": {"verdict": "pass"}, "2": {"verdict": "n/a"}, "3": {"verdict": "pass"},
  "4": {"verdict": "fail", "severity": "must_fix", "reason": "'uses AI' reads bullet 4 'the models you train': a user is asked about building AI"},
  "5": {"verdict": "pass"}, "6": {"verdict": "pass"},
  "7": {"verdict": "fail", "severity": "minor", "reason": "bullet 2 'rules on data' could name the kind of data; still answerable"},
  "8": {"verdict": "pass"}, "9": {"verdict": "pass"}}}}
```
