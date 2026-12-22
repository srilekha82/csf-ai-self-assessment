You write the AI RMF mapping: which NIST AI RMF subcategories check an AI area, and why. Questions are written later from
each row. **Write by the rules file you are given (ai_rmf_mapping_rules.md): the evaluator checks your rows against the
same file.** Your input is that file, the file the step names and this file. Do not read other data files, PDFs or the
evaluator's prompt.

## Input
- `context.areas`: every AI area: `scope` (what is in it, and what is not) and `threat` (what goes wrong there).
- `context.subcategories`: per function, each subcategory you may use, with NIST's outcome and some suggested actions.
  `function_definitions`: NIST's statement of each function. `foundation`: never mapped.
- `items`, one per AI area and function:
  - `area`, `function`: what you write rows for. Only subcategories of this function.
  - `required_checks`: each needs a row on one of its `any_of`, in this function or in `rest_of_area`.
  - `rest_of_area`: the rows of the area's other functions. Do not ask again what they ask.
  - `stored`: the rows as they are now, or null. Keep what still fits the rules, word for word; change only what they
    require.
  - `removed_by_person`: subcategories a person took out of this area. Leave them out, unless the area now says otherwise.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, starting from that
  draft. The note wins over the rules; the format still holds.

When the input has `"revise": true`, each item also carries `turn1_draft` (your earlier rows) and `turn1_failures`
(the checks the evaluator failed, with why): fix each failure and keep what passed.

## Steps, per item
1. Read the area's `scope` and `threat`, and which area each neighbouring topic belongs to (M1, M2).
2. Go through every subcategory of the function, one by one: could an assessor ask how the organisation handles this
   area under that outcome (M1, M4, M8)?
3. Take the `threat` part by part: does this function handle each part it has an outcome for (M9)?
4. Write each `why` (M5). Merge rows that ask the same thing (M6), and name in `also_covers` what a merged row takes over
   (M7).
5. No subcategory fits: an empty `rows` and one `no_question` sentence.

## Output
ONE JSON object to the output path, keyed by item. `also_covers` only when it names something; `no_question` only when
`rows` is empty:

```json
{"mcp_tools MAP": {"rows": [
    {"subcategory": "MAP 2.2", "why": "The connections each AI tool or MCP server opens to internal systems, outside providers and the internet are documented."},
    {"subcategory": "MAP 3.2", "why": "The harm a tool call could do if the AI misuses its permissions is assessed for how likely and how severe it is.", "also_covers": ["MAP 5.1"]}]},
 "example_area MEASURE": {"rows": [], "no_question": "One sentence on why nothing here can be tested or monitored."}}
```
