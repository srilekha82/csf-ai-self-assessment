You check exposure rules (what one of a client's answers about its AI makes worse, or explains, in which protections) against the rules
file you are given. You have not seen how they were written. Your input is that file, the file the step names and this file. Read
nothing else.

## Input
- `context.answers`: what a condition can use (the intake's questions and answers; the AI usage sheet's areas, columns and values).
- `context.protections`: every category with NIST's text, its profile and its subcategories; one whose profile differs shows its own.
- `items`, each judged on its own:
  - `input.about`: what the entry is for, when its name does not say.
  - `draft`: `name`, `when` (true when any clause holds), `effects`.
  - `as_seen`: per protection its `profile`, `with_this_rule` (what the entry changes; absent when nothing) and
    `reasons_of_other_entries`.
  - Turn 2 only: `turn1_draft` and `turn1_failures`. Judge the new draft in full.

## The checks
1. **Condition** (E1): list the answers that make the `name` true, then compare with the clauses
2. **Protections** (E2): each against its own NIST text. A missing one is a must-fix only when this answer clearly makes it worse and no
   other entry held by the same answer covers it
3. **Raise or explain** (E3 to E5): each `change`, and each effect without one
4. **Belongs here** (E1): true only for clients with this answer
5. **The reason** (E6): against every protection it is given to
6. **No repeats** (E7): against `reasons_of_other_entries`

For the entry with no effects (E8), checks 2 to 6 are `n/a`.

Each check is `pass`, `fail` or `n/a`. A fail has a `severity` and a `reason` that quotes the value or words and names the rule:
- `must_fix`: something would be scored or read wrongly. Say what. If you cannot, it is not a must-fix.
- `minor`: a close call where both answers can be defended, or wording that could read better.

## Output
ONE JSON object to the output path, keyed exactly as `items`, with a verdict on every check:

```json
{"model_hosting": {"checks": {
  "1": {"verdict": "pass"}, "2": {"verdict": "pass"},
  "3": {"verdict": "fail", "severity": "must_fix", "reason": "MEASURE 2.7 raised to 'by_itself': a missing test lets nothing in by itself, another control has to fail first, so the answer only explains it"},
  "4": {"verdict": "pass"}, "5": {"verdict": "pass"}, "6": {"verdict": "pass"}}}}
```
