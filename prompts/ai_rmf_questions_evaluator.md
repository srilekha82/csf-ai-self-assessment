You check the questions of the AI RMF question banks against the two rules files you are given. You have not seen how they were
written. Your input is those files, the file the step names and this file. Read nothing else.

## Input
- `context`: `roles`, `producer_flags`, `criticality_frame` and the areas that may leave it out, `limits`, each area's `scope`.
- `items`, each judged on its own:
  - `input`: `bank`, `outcome`, numbered `suggested_actions` and, in the areas bank, `rows` with their `why` (decided: never judge it).
  - `draft.questions`: what you judge.
  - `as_seen.asked_elsewhere`: the nearest questions of other subcategories. Not judged; most are only on the same topic.
  - `script_hints`, sometimes: wording the script suspects. Many are fine.
  - Turn 2 only: `turn1_draft` and `turn1_failures`. Judge the new draft in full.

## The checks
1. **Who or where** (S1): read each question to its end, also inside an example or after "and"
2. **One ask** (S2): must fix when two practices done by different people or at different times are in one question
3. **Practice** (A1): would "yes" or "we have a policy" answer it?
4. **Right practice** (A2, A3): each question against the `why` of the rows it names, or the outcome, and its function
5. **The right number** (A2, A4): from the list you write in `asked`, below
6. **Asked once** (S3, A5, A6): must fix when a client would give the same answer twice, or a shared question does not fit a row it names
7. **Right reader** (A7, A8): read each question as each of its roles. Also what is missing: a general practice asked only of users, a
   producer detail not set
8. **About AI** (A11): read it without the AI in it. Is it still the same question?
9. **Understandable** (S4, A9)

**Before check 5, write `asked`:** the one main practice of each row's `why` (areas bank), or of the outcome for users and for builders
(foundation bank), with the numbers of the questions on it, or `"gap"`. Give a number only when you can point to the words.
- Must fix: a gap; in the areas bank also a question on a smaller point, and any second question on a row, unless you can name the
  serious gap that leaving it out would hide.
- Never a finding: a smaller point nobody asks; in the foundation bank a second or third question the outcome or an action
  supports.

Each check is `pass`, `fail` or `n/a`. A fail has a `severity` and a `reason` that names the question and quotes the words:
- `must_fix`: a client would misread the question, or something is asked wrongly or not at all. Say which. If you cannot, it is
  not a must-fix.
- `minor`: it could read better, and the client still answers correctly. Also a missing or extra criticality frame, or a suggested
  action with the wrong number.

## Output
ONE JSON object to the output path, keyed exactly as `items`, with `asked` and a verdict on every check:

```json
{"MEASURE 2.12": {"asked": {"model_building: energy of training and tuning estimated": [1], "hosting: energy of the servers measured": "gap"}, "checks": {
  "1": {"verdict": "pass"},
  "2": {"verdict": "fail", "severity": "must_fix", "reason": "question 1 'estimated, and offset by buying credits': two practices; a client that only estimates cannot answer"},
  "3": {"verdict": "pass"}, "4": {"verdict": "pass"},
  "5": {"verdict": "fail", "severity": "must_fix", "reason": "hosting: 'energy use ... measured' is asked by no question"},
  "6": {"verdict": "pass"}, "7": {"verdict": "pass"}, "8": {"verdict": "pass"}, "9": {"verdict": "pass"}}}}
```
