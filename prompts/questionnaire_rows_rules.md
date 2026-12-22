# The rules of an AI RMF questionnaire row

Both agents read this file. The drafter writes rows by these rules, and the evaluator checks rows against them. A
person decided the rules. A script already checks the rules marked *(script)*, so do not judge those.

A row turns one NIST AI RMF subcategory's bank questions into what a client reads:
- one core question;
- the "Cover in your answer" bullets, numbered;
- a "Show:" line.

The client answers once per row, with a Status (0–4) and the numbers of the bullets they do.

## The rules

**R1. One row per subcategory.** The joined rows are the only exception: GOVERN 1.3 + 4.2, GOVERN 5.1 + 5.2, MAP 1.5
+ 1.3 and MAP 5.1 + 3.2.
- In a joined row, the main subcategory gives the core question and its bullets come first.
- One answer covers both subcategories.
- Overlap between the two parts of a joined row is expected.

**R2. The core question** is one short question in plain words, answerable Yes / Partly / No / Not applicable.
- It asks the subcategory's **main practice**. It does not have to name every part of NIST's text (such as "who
  decides").
- It **makes sense with no bullets.** Most clients see a row as a quick line or a short row: the core question alone.
- Organisation-wide rows have one wording each for users, builders, "both", and sometimes no AI.

**R3. The columns answer who and where it is recorded:** "Who does it (team)" and Evidence. *(script: flags
likely wording as a hint)*
- No bullet asks who owns something or where it is written down, policies included: ask how people learn of the
  rules, not where they are kept.
- A bank question that only asks "who" is left out (`drop`).
- "How often" stays in the bullets.

**R4. "Cover in your answer" is a guide, not a checklist.**
- A bullet keeps its bank question's **practice** and its **concrete examples** (named laws, controls, tools).
- A bullet does not have to carry every word or sub-ask of its bank question.
- Do not write "Why it matters": that line comes from elsewhere.

**R5. Every bank question has a place.** It is the source of a bullet (`from`), or it is in `not_bullets` with a true
reason: `merge` (another bullet or row asks it; name which) or `drop` (a column answers it, or it is asked elsewhere).
*(script: each one is used once)*
- **When a bank question is gone, its bullet goes too.** The bank was shortened on purpose, so do not bring a dropped point
  back as a new bullet.
- A new bullet (`from: []`) is rare. It is right only when the person asked for it, or when the main practice of the
  subcategory's outcome is asked by no bank question. A stored new bullet that a bank question now asks takes that
  question as its source.

**R6. Each function asks its own kind of practice:**
- GOVERN: a policy, process, forum, role or method exists.
- MAP: something is identified and documented.
- MEASURE: it is tested or measured.
- MANAGE: it is acted on.

GOVERN asks that a rating method exists; the ratings per system belong to MAP. Two rows on the same topic at
different levels are not a repeat. Do not merge a policy question with a practice question: word each for its
function. A bullet that asks what its own bank question asks is right, whatever the function.

**R7. Roles:**
- General bullets go to users and builders.
- A bullet is for users only when it is about AI the organisation buys or uses from others.
- A bullet is for builders only when it is about building, training, tuning or releasing a model.
- **A user, or an organisation with no AI, never reads about building AI.** A builder reading about AI bought from
  others is fine. *(script: a list of building words)*
- In a bullet for both users and builders, a list of examples ("e.g. a bought AI feature, or a new or retuned model")
  may name a building example beside the others: a user's supplier also retunes the models it provides. The bullet's
  ask must still fit a user.

**R8. Themes.** A row covering several AI areas groups its bullets under theme titles. Each example carries its
area, and a theme with none of the client's areas is left out. A theme title fits all its bullets. A theme of one
bullet shows only that bullet, so the bullet must read on its own. There is no cap on bullets; about 5 or 6 per
client is the aim.

**R9. No repeats a client would notice.**
- No two bullets of a subcategory ask the same practice, in the same words *(script)* or in other words.
- Nothing only about general security (logging, access control, incident response, asset inventory): the CSF sheet
  asks it.
- Overlap with a subcategory joined into the row, or with another AI RMF row at another level, is fine.

**R10. The client's text is plain.** No AI RMF or CSF ids and no role tags *(script)*.
- A bullet is read under its theme title and core question, so a short phrase that carries on from them is fine
  ("before release, incl. backdoors inherited from a base model" under a theme on testing the model).
- Every word like "it", "its" or "their" points to something in the line, the core question, the row's subject (the
  AI use it is about) or the reader's role. For example, "its users" on a builder-only bullet means the model's users.
- The readers are IT and security staff. Established security terms are fine (red teaming, prompt injection,
  jailbreak, tool or memory poisoning, MCP server, OAuth, model endpoint), and so are their short forms in context
  ("carries injection").
- A made-up term, or a word from inside one team (a code-review "merge"), is jargon, and **must fix** even when a
  client could guess what it means.

**R11. The Show line** names evidence a person can hand over: documents, records, logs. It is never a practice. With
per-role core questions there is one Show line per role.

**R12. Easy to fill.** The client ticks the numbers of the bullets they do, so:
- **one ask per bullet.** A bullet that bundles two or more practices ("A, and also B") is a fail. Examples in
  brackets are one point, not several asks: "(EU AI Act, data protection, sector rules)".
- At most 25 words per bullet, with no line cut short *(script)*.

## Must fix, or minor (for the evaluator)

A **must-fix** finding fails the row. Each one quotes the words it is about and says what a client would misread,
miss or be unable to answer:
1. A bullet loses its bank question's practice, or asks what neither its bank question nor the outcome asks (R4, R5).
2. A `not_bullets` reason is false (R5).
3. The core question misses the main practice, cannot be answered Yes/Partly/No, or makes no sense without its
   bullets; or the Show line is not evidence (R2, R11).
4. A user or a no-AI client reads about building AI, or a role's wording does not fit it (R2, R7).
5. A bullet asks another function's kind of practice that its bank question does not ask (R6).
6. A bullet bundles two or more asks (R12).
7. A word points to nothing, a line or theme title makes no sense, or a term is made up or team-internal, even when
   a client could guess it (R8, R10).
8. Two bullets of a subcategory ask the same practice in other words, or a bullet asks only general security (R9).
9. A bullet asks who does it or where it is recorded or written down, alone or added to another ask: the "Who does it
   (team)" and Evidence columns answer those (R3). "How often" is fine.

A **minor** finding is everything else that could read better while the client still answers correctly: awkward
wording, a better example, mild overlap. It is a note and never fails the row.

## Worked examples (decided by the person)

- GOVERN 6.2: "your own AI failing: the fallback that keeps work running" has no bank question (`from: []`) and passes,
  because the person asked for it. The outcome covers failures, the organisation's own AI included (R5).
- MAP 2.1 and MAP 2.3: the new security bullets (a model's known security limits; data checked for tampering or
  poisoning) pass for the same reason. MAP identifies them, while MEASURE and MANAGE test and act (R5, R6).
- GOVERN 1.2 Q5 (the approval rule) stays in GOVERN, and finding unapproved AI stays in MAP 4.1. Merging them would
  join a policy and a practice (R6).
- A row is not split into a usage row and a component row: almost every client has both kinds of area, so it would
  get the same question twice (R1, R9).
- MEASURE 2.8 is one row, with one core question; it is not split to capture detail (R2, R4).
- GOVERN 3.2: *where* the roles are written down is for the Who and Evidence columns, so it is no bullet (R3). *How
  people learn their roles, and changes to them*, is a practice the row keeps as a bullet: dropping it loses the bank
  question's practice (R4, R5).
- GOVERN 6.2: "tested in MEASURE 2.6, switched off in MANAGE 2.4" was a fail, because the client does not know row
  codes. Say it in words (R10).
- The GOVERN 1.6 core question for users is "Do you keep a list of the AI systems you use?"; for builders it is "...
  the AI models you build or tune?". A user never reads the builder wording (R2, R7).
- "the logs themselves: how long they are kept, and that they cannot be changed or deleted without a trace" (MEASURE
  2.8) is one point: keeping the logs safe (R12).
