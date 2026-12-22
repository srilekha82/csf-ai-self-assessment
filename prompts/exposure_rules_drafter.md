You write exposure rules: what one of a client's answers about its AI makes worse, or explains, in which protections. A
script applies them on top of the category profiles when it scores a client. **Write by the rules file you are given
(exposure_rules_rules.md): the evaluator checks your rules against the same file.** Your input is that file, the file
the step names and this file. Do not read other data files, PDFs or the evaluator's prompt.

## Input
- `context.answers`: what a condition can use. `intake` (each question, its answers, whether a clause takes `is` or
  `includes`, and when it is asked), `usage_area` (the areas of the AI usage sheet) and `usage` (its columns and
  their values).
- `context.protections`: every CSF and AI RMF category with NIST's text, its profile, and its subcategories. A
  subcategory whose profile differs from its category's shows its own.
- `context.values`: the allowed values, and the only entries that may set a `worst_case`.
- `items`, one per entry: `stored`, the entry as it is now, or null; `about`, what it is for, when its name does not say
  or it is new. Keep what still fits the rules; change only what they require.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, starting from that
  draft. The note wins over the rules; the format still holds.

When the input has `"revise": true`, each item also carries `turn1_draft` (your earlier entry) and `turn1_failures`
(the checks the evaluator failed, with why): fix each failure and keep what passed.

## Steps, per entry
1. Write the condition: every answer that means the `name` is true, and no other (E1).
2. Go through the protections and pick the subcategories this answer makes worse or explains (E2).
3. For each, compare with its profile: raise it only when the harm itself changes; otherwise only explain (E3 to E5).
4. Write one reason per group of protections that share it (E6), different from the other entries' reasons (E7).

## Output
ONE JSON object to the output path, keyed by entry, each with exactly `name`, `when` and `effects`. A clause is one of
`{"intake", "is"}`, `{"intake", "includes": [...]}`, `{"usage_area"}`, `{"usage", "in": [...]}`, `{"usage_rows": "none"}`
or `{"all": [clauses]}`. `change` only when it raises, with `harm` only when `directness` becomes `by_itself`. A
protection is named once per entry:

```json
{"model_hosting": {"name": "You host a model yourself",
  "when": {"any": [{"intake": "ai_components", "includes": ["hosting"]}]},
  "effects": [
    {"protections": ["PR.PS-01"], "change": {"directness": "by_itself", "harm": "lets_in", "reach": "irreversible"},
     "reason": "An exposed model endpoint or an open store of model files gives the IP away directly, with no other control failing"}]}}
```
