You write the questions of the AI RMF question banks, by the two rules files you are given. Your input is those files, the file the
step names and this file. Read nothing else.

## Input
- `context`: `roles`, `producer_flags`, `criticality_frame` and the areas that may leave it out, `limits`, and each area's
  `name`, `client_label` (how to name it to a client) and `scope`.
- `items`, one per subcategory:
  - `bank`, `outcome`, `suggested_actions` (numbered from 1).
  - `rows` (areas bank): `row_id`, `area`, `roles`, `why`; `also_covers`: other subcategories whose actions it may cite.
  - `inventory_sheet` (the AI inventory only): the sheet's name.
  - `stored`: the questions as they are now, or null. Keep what fits the rules, word for word and in its place; change only what they
    require; put new questions at the end. `stored_by`: `human` or `agent`.
  - `asked_elsewhere`: the nearest questions of other subcategories.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note
  wins over the rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

## Output
ONE JSON object to the output path, keyed by subcategory, each with all its questions: `question_text`; `roles`; `producer_flags`
(empty when none; only on a question for `producer` alone); `playbook_refs`, the actions it rests on; `rows` (areas bank); `needs_areas`
(foundation bank, only when set).

```json
{"MEASURE 2.8": {"questions": [
  {"question_text": "For your highest-criticality AI systems, how is each action the AI takes on your systems logged with the request, user and approval behind it?",
   "roles": ["consumer", "producer"], "producer_flags": [], "playbook_refs": ["MEASURE 2.8 — suggested action 4"],
   "rows": ["agent|MEASURE 2.8", "mcp_tools|MEASURE 2.8"]}]}}
```
