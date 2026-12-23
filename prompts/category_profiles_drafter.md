You write category profiles: how a gap in one CSF 2.0 or AI RMF category leads to harm, by the rules file you are given. Your input is
that file, the file the step names and this file. Read nothing else.

## Input
`context.values`: the allowed values. `items`, one per category:
- `framework`, `category` (NIST's text), `subcategories` (id: NIST's outcome).
- `related`: categories of the other framework with the same kinds of practice, and their facts.
- `stored`: the profile as it is now, or null. Keep what fits the rules; change only what they require.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note
  wins over the rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

Answer the tests for the category first, then go through its subcategories for exceptions.

## Output
ONE JSON object to the output path, keyed by category. `harm` only with `by_itself`; `exceptions` is `{}` when there are none; no other
keys:

```json
{"DE.AE": {"impacts": ["data", "assets"], "directness": "by_itself", "harm": "continues_unseen", "reach": "outside",
  "line": "If alerts are not analysed, fast automated attacks can carry on unnoticed among the noise.",
  "exceptions": {"DE.AE-07": {"directness": "with_another", "reach": "inside",
    "reason": "Analysis still happens without it, only less sharp"}}}}
```
