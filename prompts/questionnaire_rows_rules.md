# Questionnaire row rules

A row turns one AI RMF subcategory's bank questions into what a client reads: one core question, numbered bullets and a "Show:"
line. The client answers once, with a Status and the numbers of the bullets they do. The shared rules (S1 to S4) hold for the core
question and for every bullet.

**R1. The core question** is short, asks the subcategory's **main practice**, and is answered Yes, Partly, No or Not applicable. It
makes sense with no bullets: most clients see only it. Organisation-wide rows have one wording each for users, builders, both, and
sometimes no AI.

**R2. A bullet keeps its bank question's practice and concrete examples** (named laws, controls, tools), not every word. Leave out
"why it matters". It is one point: at most 25 words, not cut short *(script)*. Examples in brackets are one point.

**R3. Every bank question has a place** *(script: once)*: in a bullet's `from`, or in `not_bullets` with a true reason: `merge` (another
bullet or row asks it: name which) or `drop` (a column answers it, or it is asked elsewhere). When a bank question is gone, its
bullet goes too.
- A new bullet (`from: []`) is right only when the person asked for it, or no bank question asks the outcome's main practice.

**R4. Each function asks its own kind.** GOVERN: a policy, process, forum, role or method exists. MAP: identified and documented.
MEASURE: tested or measured. MANAGE: acted on. A bullet that asks what its bank question asks is right, whatever the function.

**R5. Each role reads only what fits it.** General bullets go to users and builders. For users only: AI bought or used from others.
For builders only: building, training, tuning or releasing a model. A user or an organisation with no AI never reads about building
AI *(script: a list of words)*; as one example beside others in a bullet for both, it is fine.

**R6. Themes.** A row covering several AI areas groups its bullets under titles that fit all of them. A bullet alone in its theme is
shown without the title, so it reads on its own. Aim for 5 or 6 bullets a client.

**R7. No repeats** (S3) in a subcategory. Nothing that is only general security: the CSF sheet asks it. Overlap with a joined
subcategory, or with another row at another level, is fine.

**R8. Clear in place.** A bullet is read under its theme title and core question: a short phrase that carries on from them is fine. No
role tags *(script)*, no row codes: say it in words.

**R9. The Show line** names evidence a person can hand over: documents, records, logs. Never a practice. One per role when the core
question is per role.

**R10. Joined rows** (one answer covers both subcategories): the main subcategory gives the core question, and its bullets come first.

## Hard cases
- Where the roles are written down is no bullet; how people learn their roles and changes to them is one.
- The approval rule (GOVERN 1.2) and finding unapproved AI (MAP 4.1) stay apart: a rule and a practice.
- "How long the logs are kept, and that they cannot be changed without a trace" is one point: keeping the logs safe.
- GOVERN 6.2's fallback for your own AI, and MAP 2.1's and 2.3's security bullets, have no bank question and are right: the person
  asked for them.
