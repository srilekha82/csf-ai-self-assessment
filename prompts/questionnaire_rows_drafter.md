You write the rows of the AI RMF sheet of a self-assessment questionnaire, by the two rules files you are given. Your input is those
files, the file the step names and this file. Read nothing else.

## Input
- `context`: what `roles`, `producer_flags` and `ai_areas` mean.
- `items`, one per row:
  - `subcategories`: the row's and any joined into it, each with `function`, `outcome`, `bank` (`foundation`: once for the
    organisation, by role; `areas`: per AI area) and numbered `bank_questions` with their `roles`, `producer_flags`, `needs_areas`, `areas`.
  - `stored`: the row as it is now, or null. Keep what still fits, word for word. Its question numbers may be an older bank's: match
    each bullet by what it asks, and write the numbers of `bank_questions`. Themes name bullets by position: renumber them.
  - `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note wins
    over the rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

## How a row is written down
1. **Bullets:** `{"text", "from": [bank question numbers]}`. The text completes "Cover in your answer:": lower case, no question
   mark, no "how do you". What is left out: `not_bullets`, `{"<n>": {"kind": "merge" | "drop", "note": why}}`.
2. **Core question:** text, or for `foundation` rows one per role: `consumer`, `producer`, `both`, plus `none` when an organisation with
   no AI is asked (it assumes no AI and no AI policy, and some bullets carry `none`). Text is enough when all questions are for
   one kind of reader.
3. **`show`:** text, or one per role as the core question.
4. **`roles`** on every bullet of a `foundation` row, from `consumer`, `producer`, `none`.
5. **`areas` rows:** a new bullet lists its `areas`. `themes`, always from five areas on: `{"title": "What goes in", "bullets":
   [["MAP 1.1", 1], ["MAP 1.1", 3]]}`, each bullet of the row and its joined rows in exactly one. `question_shadow_ai` and
   `show_shadow_ai`, when needed: for an organisation reached only through AI used without approval.

## Output
ONE JSON object to the output path, keyed by row, each holding the row's subcategory and every one joined into it. A joined one has
`bank`, `joined_into`, `bullets` and `not_bullets` only. No `decided_by` or `status`. Shortened example:

```json
{"GOVERN 1.1": {"GOVERN 1.1": {
  "bank": "foundation",
  "question": {"consumer": "Do you keep track of the laws and regulations that apply to the AI you use?",
               "producer": "Do you keep track of the laws and regulations that apply to the AI models you build, including their training data?",
               "both": "Do you keep track of the laws and regulations that apply to the AI you use and the models you build?"},
  "show": "Register of AI legal requirements with its last review; training records",
  "bullets": [
    {"text": "how you learn of new or changed rules (EU AI Act, data protection, sector rules)", "from": [1], "roles": ["consumer", "producer"]},
    {"text": "rules on personal or copyrighted training data", "from": [5], "roles": ["producer"]}
  ],
  "not_bullets": {"2": {"kind": "drop", "note": "Who owns the register: the 'Who does it' column."}}
}}}
```
