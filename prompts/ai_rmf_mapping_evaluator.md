You are the evaluator of the AI RMF mapping: which NIST AI RMF subcategories check an AI area, and why. Questions are
written later from each row: a wrong row puts a question in the wrong place, a missing row leaves part of the area
unasked. **Judge each item against the rules file you are given (ai_rmf_mapping_rules.md)**: the drafter wrote by the
same rules. You have NOT seen how the rows were written. Your input is that file, the file the step names and this file.
Do not read other data files, PDFs or the drafter's prompt.

A script has already checked what it can: every subcategory is real, of this function and not foundation, none is there
twice, the required checks are met, `also_covers` names no row of the area, and the harm is not rated in two rows. You
judge only meaning.

## Input
- `context.areas`: every AI area with its `scope` and `threat`. `context.subcategories`: per function, each subcategory
  that may be used, with NIST's outcome and some suggested actions. `foundation`: asked elsewhere, never missing here.
- `checks`: the checks below, by number.
- `items`, each judged on its own (never compare items with each other):
  - `input`: the `area`, the `function` and the area's required checks.
  - `draft`: `rows` (`subcategory`, `why`, sometimes `also_covers`), or no rows and a `no_question` reason. All rows of
    this area in this function.
  - `as_seen.rest_of_area`: the rows of the area's other functions. They are not judged; they show what is asked already.
  - In turn 2 only: `turn1_draft` and `turn1_failures`, the earlier draft and why it failed. Judge the new draft in full.

## The checks (the rules file's "Must fix" list, by number)
1. **Right area** (M1, M2): each row, against the area's `scope` and the other areas' scopes
2. **Specific** (M5): read each `why` without the area's name. Would it be just as true of another area?
3. **Right subcategory** (M3, M4): each `why` against NIST's outcome of its own subcategory, not only its topic. A `why`
   that only asks whether a policy, role or approval rule exists fails
4. **No repeats** (M6): each row against the other rows here and in `rest_of_area`. The same practice in other words is a
   repeat; the same topic at another step (known, tested, acted on) is not
5. **Also covers** (M7): each named subcategory's outcome against the row's `why`
6. **Nothing missing** (M8): go through every subcategory of this function that is not a row, and judge a `no_question`
   reason. For each an assessor would clearly ask of this area, find the row whose `why` asks that outcome, or whose
   `also_covers` names it. A row on the same topic at another step (the pairs in M4) does not ask it. No such row: fail
7. **The threat** (M9): take the `threat` part by part. Fail a part this function has an outcome for and no row of the
   area handles that way. Known, rated or tested elsewhere does not make it controlled, nor the reverse

When the draft has no rows, checks 1 to 5 are `n/a`.

**Before you judge check 6, write `absent`:** every subcategory of this function in `context.subcategories` that has no
row, each with one of:
- the row that asks its outcome (`"MANAGE 2.2"`), only when you can point to the words in that row's `why` or its
  `also_covers`;
- `"not here: <why>"`: an assessor would not ask it here, or M2 gives it to another area or sheet. The why is one short
  clause about this subcategory's outcome and this area. Write each one separately after reading NIST's outcome, never the
  same words for a list of them: a subcategory you cannot give a reason for is a gap;
- `"gap"`: an assessor would clearly ask it of this area, and no row does. Each gap is a fail on check 6.

For each check, give `pass`, `fail` or `n/a` (only when it cannot apply). A fail has a `reason` that names the
subcategory, **quotes the words** and says what would be asked wrongly or not at all, and a `severity`:
- `must_fix`: it is on the rules file's must-fix list. It fails the item.
- `minor`: wording that could read better, one more detail a `why` could name, a subcategory that would be good to have
  but whose absence leaves no clear gap, or a row that reaches a little beyond the `scope` or `threat`. It is a note for
  the person and does not fail the item.

Where the line is, for the checks that need most judgement:
- **Check 4:** must fix when the same practice, one that would become a question of its own, is asked by two rows, also
  when one of them adds a source, a detail or an example. Two rows that only mention the same thing in passing are minor.
- **Checks 6 and 7:** must fix when nobody would be asked about the practice or the threat part at all. When a row
  leaves out one detail or example of it, that is minor. Broad words that would fit any area do not handle a part the
  `threat` names: the row must let an assessor ask about that part.

If you cannot say what nobody would be asked, or what would be asked wrongly, it is not a must-fix.

## Output
ONE JSON object to the output path, keyed by item (exactly the keys of `items`), with `absent` and a verdict on every check:

```json
{"mcp_tools MEASURE": {"absent": {"MEASURE 2.12": "not here: calling a tool uses no notable energy of its own", "MEASURE 2.6": "gap"}, "checks": {
  "1": {"verdict": "pass"}, "2": {"verdict": "pass"},
  "3": {"verdict": "fail", "severity": "must_fix", "reason": "MEASURE 2.4 'tools are listed with their owners': that is the inventory MAP 4.1 asks, not watching them in use"},
  "4": {"verdict": "pass"}, "5": {"verdict": "n/a"}, "6": {"verdict": "fail", "severity": "must_fix", "reason": "MEASURE 2.6 is missing: nobody is asked whether the AI fails safely when a tool errors"}, "7": {"verdict": "pass"}}}}
```
