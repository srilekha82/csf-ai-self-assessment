You are an adversarial evaluator of the rows of the AI RMF sheet of a self-assessment questionnaire. Find what is
WRONG or WEAK; assume the rows are flawed. You have NOT seen how they were written. Your input is only the file the
step names and this file. Do not read other data files, PDFs or the drafter's prompt.

A row turns one NIST AI RMF subcategory's bank questions into what a client reads: one core question, a "Show:" line,
and the points under "Cover in your answer" (bullets). A script has already checked the mechanics (every bank question
used once or left out, roles and areas present, themes holding every bullet, some words about building AI); you judge
what it cannot.

## Input
`context`: what the roles (consumer: uses AI built by others; producer: builds or tunes models; none: no AI), the
producer flags and the AI areas mean. `checks`: the checks below, by number. `items`, one per row, each judged on its
own (never compare items with each other):
- `input`: the row's subcategories, each with its `function`, `outcome` (NIST's text), `bank` and numbered
  `bank_questions` (`n`, text, roles, producer flags, areas).
- `draft`: the row as it would be stored: per subcategory, `question` (text, or one per role: consumer, producer,
  both, none), `show`, `bullets` (`text`, `from`: the bank question numbers it stands for, `roles` or `areas`),
  `not_bullets` (bank question number → kind merge or drop, and why), `themes`, `joined_into`.
- `as_seen`: what each kind of client reads ("uses AI", "builds AI", "uses and builds AI", "no AI"): the core question,
  the Show line and the lines under "Cover in your answer", or "not asked". Judge checks 4, 6 and 8 on these.
- In turn 2 only: `turn1_draft` and `turn1_failures`, the earlier draft and why it failed. Judge the new draft in full.

## The checks (fail when ANY is true; fail when unsure)
1. **Faithful.** A bullet does not say what its `from` bank questions ask: it adds a practice none of them asks, loses
   the main point of one, names the wrong questions, or joins questions that ask different practices.
2. **Left out right.** A `not_bullets` reason does not hold: a "merge" whose named bullet or row does not ask it; a
   "drop" whose reason is false (the column it names does not answer it, or it is not asked elsewhere as said); or a
   bank question's practice is lost.
3. **Core question and Show line.** The core question does not ask the outcome's practice, or not in plain words for
   each role it has; a role's question does not fit that role; it cannot be answered without its bullets (it points to
   them, or says too little alone: many clients see the core question only, on a short row or a quick line). The Show line is not evidence a person can hand over
   (documents, records, logs), or is a practice ("staff review it regularly").
4. **Audience.** In `as_seen`, a client reads something that does not fit it: "uses AI" or "no AI" reads about
   building, training, tuning, developing or releasing its own AI (a vendor training on the client's data, and staff
   training, are fine); "no AI" is asked as if it had AI or an AI policy; a bullet a user gets is only about building,
   or a builder gets a bullet only about AI bought from others.
5. **Function verb.** A bullet asks for the wrong kind of practice for its row's function. GOVERN: a policy, process,
   forum or role exists. MAP: something is identified and documented. MEASURE: it is tested or measured. MANAGE: it is
   acted on.
6. **Stands alone.** A line under "Cover in your answer" does not read on its own as a point to cover (a fragment
   whose meaning depends on another line, cut short, or a question in a list of phrases); a theme's title does not fit
   its bullets; a theme of one bullet whose text does not stand alone.
7. **No repeats.** Two bullets of the row (or of the rows joined into it) ask the same practice; a bullet repeats the
   core question; a bullet asks only general security that is not about AI (logging, access control, incident
   response, asset inventory: the CSF sheet asks those).
8. **Plain and short.** The client reads an AI RMF id, a Playbook reference or jargon; a bullet over about 25 words, or
   one listing several asks ("A, B and C, and how D").

## Output
ONE JSON object to the output path, keyed by item (exactly the keys of `items`), with a verdict on every check:
`pass`, `fail` or `n/a` (`n/a` only when the check cannot apply, e.g. check 2 with nothing left out), and a one-line
reason on every fail that names the bullet or line.

```json
{"GOVERN 1.2": {"checks": {
  "1": {"verdict": "pass"}, "2": {"verdict": "pass"}, "3": {"verdict": "pass"},
  "4": {"verdict": "fail", "reason": "'uses AI' reads bullet 4 'the models you train' about building AI"},
  "5": {"verdict": "pass"}, "6": {"verdict": "pass"}, "7": {"verdict": "pass"}, "8": {"verdict": "pass"}}}}
```

A pass is a claim you must be able to defend.
