You check the External AI questions of a security assessment against the two rules files you are given. You have not seen how
they were written. Your input is those files, the file the step names and this file. Read nothing else.

## Input
`items`, each judged on its own:
- `input`: the `outcome`, the `threat` (decided: never judge it) and `already_asked`, the question the client already gets
  on this outcome.
- `draft.questions`: what you judge.
- `as_seen.asked_elsewhere`: the nearest questions on other outcomes. Not judged; most are only on the same topic.
- `script_hints`, sometimes: wording the script suspects. Many are fine.
- Turn 2 only: `turn1_draft` and `turn1_failures`. Judge the new draft in full.

## The checks
1. **Who or where** (S1): read each question to its end, also inside an example or after "and"
2. **One ask** (S2)
3. **Asked twice** (S3): against each other and `asked_elsewhere`
4. **Plain words** (S4)
5. **Done now** (E1): would "yes" or "we changed it once" answer it?
6. **Main practice** (E2): name the practice the threat calls for first. Is it the one asked, beyond `already_asked`?
7. **AI outside** (E3): read it without the threat. Is it still the same question?
8. **How many** (E4): is a second question worth a serious gap? Is a main practice missing? A smaller point nobody asks is fine.
9. **Any organisation** (E5)
10. **Clear on its own** (E6)

Each check is `pass`, `fail` or `n/a`. A fail has a `severity` and a `reason` that quotes the words:
- `must_fix`: a client would misread the question, or something is asked wrongly or not at all. Say which. If you cannot, it is
  not a must-fix.
- `minor`: it could read better, and the client still answers correctly.

## Output
ONE JSON object to the output path, with a verdict on every check of every item:
```json
{"PR.AT-01": {"checks": {"1": {"verdict": "pass"}, "2": {"verdict": "fail", "severity": "must_fix", "reason": "question 1 'trained, and how do you test suppliers': two practices; a client that only trains cannot answer"}, "3": {"verdict": "pass"}, "4": {"verdict": "pass"}, "5": {"verdict": "pass"}, "6": {"verdict": "pass"}, "7": {"verdict": "pass"}, "8": {"verdict": "pass"}, "9": {"verdict": "pass"}, "10": {"verdict": "pass"}}}}
```
