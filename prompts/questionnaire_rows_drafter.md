You write the rows of the AI RMF sheet of a self-assessment questionnaire. A row turns one NIST AI RMF subcategory's
bank questions into what a client reads: one core question, a "Show:" line, and the points under "Cover in your
answer" (bullets). The bank questions themselves were written and checked before; you do not change what they ask,
you turn them into a row a person can answer in a few minutes. **Write by the rules file you are given
(questionnaire_rows_rules.md): the evaluator checks your rows against the same rules.** Your input is that file, the
file the step names and this file. Do not read other data files, PDFs or the evaluator's prompt.

## Input
`context`: `roles` (what consumer, producer and none mean), `producer_flags`, `ai_areas` (id, the name the client
sees, and whether only producers have it). `items`, one per row:
- `row`: the row's subcategory id.
- `subcategories`: the row's subcategory and any joined into it (one answer covers both). Per subcategory: `function`
  (GOVERN, MAP, MEASURE, MANAGE), `outcome` (NIST's text), `bank` (`foundation`: asked once for the organisation, by
  role; `areas`: asked per AI area), and `bank_questions`, numbered from 1 (`n`), each with its `roles`,
  `producer_flags`, `needs_areas` and, in the area bank, the `areas` it is asked for.
- `stored`: the row as it is now, or null. Keep what still fits, word for word; change only what the bank questions or the
  rules require. **Its question numbers may be those of an older bank:** match each bullet to a bank question by what it
  asks, never by its number, and write the numbers of `bank_questions`. A bullet no bank question asks any more goes
  (R5). Themes name bullets by position: renumber them.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, starting from that
  draft. The note wins over the rules; the format still holds.

When the input has `"revise": true`, each item also carries `turn1_draft` (your earlier row) and `turn1_failures`
(the checks the evaluator failed, with why): rewrite those rows, fixing each failure and keeping what passed.

## How a row is written down (the rules say what goes in it)
1. **Bullets:** `{"text": ..., "from": [bank question numbers]}`. A bullet's text is a phrase that completes "Cover
   in your answer:": lower case, no question mark, no "how do you". A new bullet has `from: []`. Every bank question
   is in exactly one bullet's `from`, or in `not_bullets` as `{"kind": "merge" | "drop", "note": why}`.
2. **Core question:** text, or, for organisation-wide rows (`foundation`), one per role:
   `{"consumer": ..., "producer": ..., "both": ...}`, plus `none` when the row is asked of an organisation with no AI
   (then some bullets carry the role `none`, and the `none` question assumes no AI and no AI policy). A row whose bank
   questions are all for one kind of reader may have one question as text. Never lean on the bullets ("Do you do the
   following?").
3. **Show line:** `show`, text, or one per role when the core question is per role.
4. **Roles** (organisation-wide rows): every bullet lists who gets it: `["consumer", "producer"]`, `["consumer"]`,
   `["producer"]`, with `"none"` added where it applies.
5. **Area rows** (`areas`): a new bullet lists its `areas`. A row covering several areas groups its bullets into
   `themes` when they fall into groups (always from five areas on):
   `{"title": "What goes in", "bullets": [["MAP 1.1", 1], ["MAP 1.1", 3]]}`, with the subcategory and bullet number,
   and every bullet of the row and of the rows joined into it in exactly one theme. An area row may add
   `question_shadow_ai` and `show_shadow_ai`: what an organisation reached only through Shadow AI (AI used without
   approval) is asked.

## Output
ONE JSON object to the output path, keyed by row: the value holds the row's subcategory and every subcategory joined
into it, each as its entry would be stored. A joined subcategory's entry has `bank`, `joined_into` (the row) and its
`bullets` (and `not_bullets`), no question or Show line. Do not add `decided_by` or `status`. The example is shortened (its bank has more questions, all of which a real
row accounts for):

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
