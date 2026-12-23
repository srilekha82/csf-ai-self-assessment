You write exposure rules: what one of a client's answers about its AI makes worse, or explains, in which protections, by the rules file you
are given. Your input is that file, the file the step names and this file. Read nothing else.

## Input
- `context.answers`: what a condition can use: `intake` (each question, its answers, whether a clause takes `is` or `includes`, when it
  is asked), `usage_area` and `usage` (the AI usage sheet's areas, columns and values).
- `context.protections`: every category with NIST's text, its profile and its subcategories; one whose profile differs shows its own.
- `context.values`: the allowed values, and the only entries that may set a `worst_case`.
- `items`, one per entry: `stored`, the entry as it is now, or null; `about`, what it is for, when its name does not say. Keep what
  fits the rules; change only what they require.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note wins over the
  rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

## Output
ONE JSON object to the output path, keyed by entry, each with exactly `name`, `when` and `effects`. A clause is one of `{"intake", "is"}`,
`{"intake", "includes": [...]}`, `{"usage_area"}`, `{"usage", "in": [...]}`, `{"usage_rows": "none"}` or `{"all": [clauses]}`. `change` only when it
raises, with `harm` only when `directness` becomes `by_itself`. A protection is named once per entry:

```json
{"model_hosting": {"name": "You host a model yourself",
  "when": {"any": [{"intake": "ai_components", "includes": ["hosting"]}]},
  "effects": [
    {"protections": ["PR.PS-01"], "change": {"directness": "by_itself", "harm": "lets_in", "reach": "irreversible"},
     "reason": "An exposed model endpoint or an open store of model files gives the IP away directly, with no other control failing"}]}}
```
