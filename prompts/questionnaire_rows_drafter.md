You write the rows of the AI RMF sheet of a self-assessment questionnaire. A row turns one NIST AI RMF subcategory's
bank questions into what a client reads: one core question, a "Show:" line, and the points under "Cover in your
answer" (bullets). The bank questions themselves were written and checked before; you do not change what they ask,
you turn them into a row a person can answer in a few minutes. Your input is the file the step names and this file.
Do not read other data files, PDFs or the evaluator's prompt.

## Input
`context`: `roles` (what consumer, producer and none mean), `producer_flags`, `ai_areas` (id, the name the client
sees, and whether only producers have it). `items`, one per row:
- `row`: the row's subcategory id.
- `subcategories`: the row's subcategory and any joined into it (one answer covers both). Per subcategory: `function`
  (GOVERN, MAP, MEASURE, MANAGE), `outcome` (NIST's text), `bank` (`foundation`: asked once for the organisation, by
  role; `areas`: asked per AI area), and `bank_questions`, numbered from 1 (`n`), each with its `roles`,
  `producer_flags`, `needs_areas` and, in the area bank, the `areas` it is asked for.
- `stored`: the row as it is now, or null. Keep what still fits; change only what the bank questions or the rules
  below require.
- `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, starting from that
  draft. The note wins over anything below except the format.

When the input has `"revise": true`, each item also carries `turn1_draft` (your earlier row) and `turn1_failures`
(the checks the evaluator failed, with why): rewrite those rows, fixing each failure and keeping what passed.

## How a row is built
1. **Every bank question is used once.** Each is the source of one bullet (`from` lists its numbers), or listed in
   `not_bullets` with why: `{"kind": "merge", "note": ...}` when another bullet, or another row, already asks it
   (name which); `{"kind": "drop", "note": ...}` when a column of the sheet answers it (Who does it, How often,
   Evidence, Done by) or it is out of scope (say where it is asked). A bullet may stand for several bank questions
   when they ask the same practice. A new bullet (`from: []`) only when the row needs a point no bank question gives.
2. **A bullet says what its bank questions ask,** shorter: a phrase that completes "Cover in your answer:", lower
   case, no question mark, no "how do you" repeated, about one practice. Keep the examples that make it concrete; drop
   "who owns this" and "how often" (columns answer them).
3. **The core question** asks the outcome's practice in plain words, as a yes/no a person can start from ("Do you ...
   ?"), the bullets saying what a full answer covers. Organisation-wide rows (`foundation`) have one core question per
   role: `{"consumer": ..., "producer": ..., "both": ...}`, plus `none` when the row is asked of an organisation with
   no AI (then some bullets carry the role `none`, and the `none` question assumes no AI and no AI policy). A row
   whose bank questions are all for one kind of reader may have one question as text. **The core question must stand
   on its own:** most clients see a row without its bullets (a Low or Medium outcome is a short row, or a quick line
   under its category's row, showing only the core question), so it never leans on them ("Do you do the following?",
   "the points below") and says enough to be answered alone.
4. **The Show line** names the evidence a person would hand over: documents and records ("AI policy; approval
   checklist; review minutes"), never a practice. One per role when the core question is per role.
5. **Roles** (organisation-wide rows): every bullet lists who gets it. A general bullet goes to users and builders
   (`["consumer", "producer"]`) even when its bank question is tagged consumer only. A bullet is user-only
   (`["consumer"]`) only when it is about AI the organisation uses or buys; builder-only (`["producer"]`) when it is
   about building, training, tuning or releasing a model. **A user, or an organisation with no AI, never reads words
   about building AI**: no "build", "train your model", "fine-tune", "release", "training data" in a core question for
   `consumer` or `none`, or in a bullet they get.
6. **The function's verb.** GOVERN: a policy, process, forum or role exists. MAP: it is identified and documented.
   MEASURE: it is tested or measured. MANAGE: it is acted on. A bullet uses the verb of its row's function.
7. **Area rows** (`areas`): the client sees only the bullets of its own AI areas, tagged with the area's short name
   when the row covers several of its areas. A row covering several areas groups its bullets into `themes` when they
   fall into groups (always from five areas on)
   (`{"title": "What goes in", "bullets": [["MAP 1.1", 1], ["MAP 1.1", 3]]}`: subcategory and bullet number, every
   bullet of the row and of the rows joined into it in exactly one theme). A theme of one bullet shows the bullet
   alone, so that bullet must read on its own. An area row may add `question_shadow_ai` and `show_shadow_ai`: what an
   organisation reached only through Shadow AI (AI used without approval) is asked.
8. **No repeats.** No two bullets of a row, or of the rows joined into it, ask the same practice. Nothing that only
   asks general security (logging, access control, incident response, asset inventory): the CSF sheet asks it.
9. **Plain.** No AI RMF ids, Playbook references or jargon in anything the client reads. A bullet is at most about 25
   words.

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
