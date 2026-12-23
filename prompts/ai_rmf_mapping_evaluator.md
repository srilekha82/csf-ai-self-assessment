You check the AI RMF mapping (which AI RMF subcategories check an AI area, and why) against the rules file you are given. You have
not seen how it was written. Your input is that file, the file the step names and this file. Read nothing else.

## Input
- `context`: `areas` (every AI area's `scope` and `threat`); `subcategories` (per function, with NIST's outcome and some suggested
  actions); `foundation` (asked elsewhere, never missing here).
- `items`, each judged on its own:
  - `input`: the `area`, the `function` and the required checks.
  - `draft`: `rows` (`subcategory`, `why`, sometimes `also_covers`), or a `no_question` reason.
  - `as_seen.rest_of_area`: the rows of the area's other functions. Not judged; they show what is asked already.
  - Turn 2 only: `turn1_draft` and `turn1_failures`. Judge the new draft in full.

## The checks
1. **Right area** (M1, M2)
2. **Specific** (M5): read each `why` without the area's name. Would it be just as true of another area?
3. **Right subcategory** (M3, M4): each `why` against NIST's outcome of its own subcategory, not only its topic
4. **No repeats** (M6): against the other rows and `rest_of_area`. Must fix when a practice that would be a question of its own is asked
   by two rows. Two rows that mention the same thing in passing are minor
5. **Also covers** (M7)
6. **Nothing missing** (M8): from the list you write in `absent`, below
7. **The threat** (M9): part by part. Must fix when this function has an outcome for a part and no row lets an assessor ask about it

With no rows, checks 1 to 5 are `n/a`.

**Before check 6, write `absent`:** every subcategory of this function that has no row, each with one of:
- the row that asks its outcome (`"MANAGE 2.2"`), when you can point to the words in its `why` or `also_covers`;
- `"not here: <why>"`: one short clause of its own on why an assessor would not ask it here, or where M2 puts it;
- `"gap"`: an assessor would clearly ask it and no row does. Each gap is a must-fix on check 6.

Each check is `pass`, `fail` or `n/a`. A fail has a `severity` and a `reason` that names the subcategory and quotes the words:
- `must_fix`: something would be asked wrongly or twice, or nobody would be asked it at all. Say which. If you cannot, it is not a
  must-fix.
- `minor`: wording; a detail or example a row leaves out; a subcategory that would be good to have but leaves no clear gap; a row
  that reaches a little beyond the `scope`.

## Output
ONE JSON object to the output path, keyed exactly as `items`, with `absent` and a verdict on every check:

```json
{"mcp_tools MEASURE": {"absent": {"MEASURE 2.12": "not here: calling a tool uses no notable energy of its own", "MEASURE 2.6": "gap"}, "checks": {
  "1": {"verdict": "pass"}, "2": {"verdict": "pass"},
  "3": {"verdict": "fail", "severity": "must_fix", "reason": "MEASURE 2.4 'tools are listed with their owners': that is the inventory MAP 4.1 asks, not watching them in use"},
  "4": {"verdict": "pass"}, "5": {"verdict": "n/a"}, "6": {"verdict": "fail", "severity": "must_fix", "reason": "MEASURE 2.6 is missing: nobody is asked whether the AI fails safely when a tool errors"}, "7": {"verdict": "pass"}}}}
```
