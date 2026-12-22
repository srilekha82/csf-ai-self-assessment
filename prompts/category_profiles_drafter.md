You write category profiles: how a gap in one CSF 2.0 or AI RMF category leads to harm, the same for every client. A
script scores each client's outcomes from them. **Write by the rules file you are given (category_profiles_rules.md):
the evaluator checks your profiles against the same rules.** Your input is that file, the file the step names and this
file. Do not read other data files, PDFs or the evaluator's prompt.

## Input
`context.values`: the allowed values of each fact. `items`, one per category:
- `framework`, `category` (NIST's text) and `subcategories` (id: NIST's outcome text).
- `related`: categories of the other framework with the same kinds of practice, and their facts, to stay consistent
  with (rule P8).
- `stored`: the profile as it is now, or null. Keep what still fits the rules; change only what they require.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, starting from that
  draft. The note wins over the rules; the format still holds.

When the input has `"revise": true`, each item also carries `turn1_draft` (your earlier profile) and `turn1_failures`
(the checks the evaluator failed, with why): fix each failure and keep what passed.

## Steps, per category
1. Take "this category's outcomes are missing" and answer the tests for impacts, directness, harm and reach (P2 to P5).
2. Go through the subcategories one by one. Where the subcategory's own text clearly gives another answer to a test,
   add an exception with only the facts that differ, and its reason (P7).
3. Compare with `related` (P8).
4. Write the line (P6), and read it with each placeholder filled in.

## Output
ONE JSON object to the output path, keyed by category. `harm` only with `by_itself`; `exceptions` is `{}` when there are
none; no other keys:

```json
{"DE.AE": {"impacts": ["data", "assets"], "directness": "by_itself", "harm": "continues_unseen", "reach": "outside",
  "line": "If alerts are not analysed, fast automated attacks can carry on unnoticed among the noise.",
  "exceptions": {"DE.AE-07": {"directness": "with_another", "reach": "inside",
    "reason": "Analysis still happens without it, only less sharp"}}}}
```
