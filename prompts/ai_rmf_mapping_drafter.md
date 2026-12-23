You write the AI RMF mapping: which AI RMF subcategories check an AI area, and why, by the rules file you are given. Your input is
that file, the file the step names and this file. Read nothing else.

## Input
- `context`: `areas` (every AI area's `scope` and `threat`); `subcategories` (per function, those you may use, with NIST's outcome and
  some suggested actions); `function_definitions`; `foundation` (never mapped).
- `items`, one per area and function:
  - `area`, `function`: only subcategories of this function.
  - `required_checks`: each needs a row on one of its `any_of`, here or in `rest_of_area`.
  - `rest_of_area`: the rows of the area's other functions.
  - `stored`: the rows as they are now, or null. Keep what fits the rules, word for word; change only what they require.
  - `removed_by_person`: leave these out, unless the area now says otherwise.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note
  wins over the rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

Go through every subcategory of the function, then through the `threat` part by part.

## Output
ONE JSON object to the output path, keyed by item. `also_covers` only when it names something; `no_question` only when `rows` is
empty:

```json
{"mcp_tools MAP": {"rows": [
    {"subcategory": "MAP 2.2", "why": "The connections each AI tool or MCP server opens to internal systems, outside providers and the internet are documented."},
    {"subcategory": "MAP 3.2", "why": "The harm a tool call could do if the AI misuses its permissions is assessed for how likely and how severe it is.", "also_covers": ["MAP 5.1"]}]},
 "example_area MEASURE": {"rows": [], "no_question": "One sentence on why nothing here can be tested or monitored."}}
```
