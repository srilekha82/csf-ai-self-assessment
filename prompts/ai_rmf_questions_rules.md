# The rules of the AI RMF questions

Both agents read this file. The drafter writes questions by these rules, and the evaluator checks questions against
them. A person decided the rules. A script already checks the parts marked *(script)*, so do not judge those.

The question banks hold every question that could be asked. A script picks a client's questions by role, AI area and
producer details, and the questionnaire rows are built from them: usually one question becomes one bullet the client
ticks. So a question that asks two things, or the wrong thing, ends up as a bullet nobody can tick correctly.

- **One item** is one subcategory in one bank, with all its questions.
- **Foundation bank:** subcategories asked once for the organisation. They are written from NIST's outcome.
- **Areas bank:** subcategories asked per AI area. They are written from the `why` of each mapping row. The mapping is a
  person's decision: never argue with a `why`.

| Word | Meaning |
|---|---|
| `none` | An organisation that says it uses no AI |
| `consumer` (a user) | It uses AI that others built |
| `producer` (a builder) | It builds or tunes its own model |
| producer details | `built_on_existing_model`: its model starts from someone else's. `given_to_others`: it gives its model to others |

## The rules

**A1. Ask how a practice is done.** A question asks how something is done, how often, or what happens when. It is never
answered by "yes" or "we have a policy".
- The inventory question (A12) is the exception.
- A policy is asked by how the people it applies to learn of it and of its changes.

**A2. Never ask who does it, or where it is recorded.** The client answers those in the "Who does it (team)" and Evidence
columns. *(script: a sentence that starts with "Who ..." or asks "Where is ... kept"; other likely wording is a hint)*
- Not allowed: who owns, decides, approves, signs off, reviews, leads or keeps something; where it is kept, written down
  or published; which record shows it. This holds for policies too.
- **"How often" may stay,** and so may how people learn of the rules.
- "Recorded" is fine when recording is the practice ("how is each test recorded with the version it used?").
- **Who is told, and who may see or use something, are practices,** not ownership: "how are the people affected told?",
  "how is access to the prompt logs limited?"
- **When a "who" hides a practice, keep the practice.** "Who reviews these records for misuse?" becomes "... recorded, and
  reviewed for misuse". Keep it only when the `why` or the outcome asks for it; otherwise delete it.

**A3. One question, one ask.** If a client could honestly do one part and not the other, it is two questions.
- **Do not split by habit.** Keep the main ask; make the lesser one an example, or leave it out (A16).
- The steps of one job are one ask: "found, reviewed and reversed", "switched off and its keys revoked".
- Examples after "for example" are one ask, however many there are.
- "How often" after the practice is not a second ask.

**A4. Ask what the `why` or the outcome asks.**
- **Areas bank:** every row is asked, for every role its area allows *(script: that a question names the row)*. The
  question asks the **main practice** of the `why`: the one an assessor would ask first. The smaller points of the `why`
  become examples, or are left out.
- **Foundation bank:** the questions together ask the main practices of the outcome, for users and for builders.
- Nothing is asked that neither the `why`, the outcome nor a cited suggested action asks.
- What an area's `scope` gives to another area is not asked here.

**A5. Each function asks its own kind of practice.**
- **GOVERN:** a policy, process, forum, role or method exists and works.
- **MAP:** known, chosen, set or written down.
- **MEASURE:** tested, evaluated, monitored or logged.
- **MANAGE:** applied, acted on, switched off, recovered, told.

The verb of the `why` decides. If the `why` of a MAP row says a control is applied or checked, the question may too.

**A6. Share one question between areas wherever they check the same practice.** Different practices are not shared. A shared question names no area, reads
right for a client with only one of them, and asks only what all its rows ask. Two questions that read the same apart
from the area's name become one shared question.

**A7. No practice is asked twice.** Not in one subcategory, and not in two subcategories of the AI RMF banks, also not in
other words. The same words twice: *(script)*.
- The same topic at two levels is not a repeat: GOVERN asks for the approval rule, MANAGE asks how it is applied.
- One question for users and one for builders on the same practice is not a repeat.

**A8. Each role reads only what fits it.**
- **A user, or an organisation with no AI, never reads about building, training, tuning or releasing AI,** not even as
  one of two options ("use or build", "built or bought"). A supplier training on the client's data, and staff
  training, are fine. *(script: the clearest building words)*
- A practice that differs for builders gets its own builder question, about the model they build.
- **General practice is asked of both, in words that fit both.** One question for users and builders when the same words
  read right for each ("which laws apply to AI in your organisation"). When they do not, write two on the same practice:
  one about the AI a user uses, one about the models a builder builds. A question is for users only when it is about AI
  bought or used from others, or when builders have their own version.

**A9. Producer details are set only when the whole question depends on them,** and always when it does *(script: only
on questions for producers)*. Licences, customers of the model and withdrawing a release need `given_to_others`. Watching
a base model needs `built_on_existing_model`. A base model as one example among others needs neither.

**A10. No AI.** A question for `none` makes sense in an organisation with no AI and no AI policy.
- It asks only two things: the rule on whether staff may use AI, and finding and handling AI used without approval.
- Never "your AI" or "your AI systems" *(script)*. Say "AI tools staff use without approval".

**A11. `needs_areas` (foundation bank)** is set only when the question makes sense just for some ways of using AI. Name
every area that needs it. Never on a question for `none` *(script)*.

**A12. The AI inventory** (GOVERN 1.6) is the one question that asks for a list. It points to the sheet by the name in
the input. Users are asked to list the AI they use; builders, the models they build or tune. Everything else about an
AI system is a column of that sheet, not a question.

**A13. Once for all systems, most critical first (areas bank).** Never "for each AI system". A question about systems the
organisation runs starts with the `criticality_frame` in the input. The input lists the areas that may leave it out. AI
used without approval never has it. For a builder's own model: "for the models behind your most critical AI systems".

**A14. About AI, and not asked elsewhere.**
- A question that reads the same without the AI is general security. The CSF sheet asks that: patching, access control,
  logging, incident response, asset lists.
- **Code generation:** only the part that is special to AI. Reviewing, testing and scanning code is asked in the CSF sheet
  (PR.PS-06).
- AI outside the organisation is asked in the External AI sheet.

**A15. Plain words.** No AI RMF or CSF ids and no role tags *(script)*. Every "it" or "their" points to something in
the question. The readers are IT and security staff, so established security terms are fine (red teaming, prompt
injection, MCP server, OAuth). A made-up term, or a word from inside one team ("merge" for code), is not.

**A16. Few questions for each client.** The bank covers every AI area and every kind of client, and the intake picks the ones
that fit. Every question picked becomes a point the client has to read and tick, and a row should show a client
about 5 or 6 of them.
- **Areas bank: one question per mapping row.** A second one only as an exception: the `why` holds another practice that
  matters just as much, and leaving it out would hide a serious gap (switching an AI off, and keeping the work running
  without it). Never three *(script)*.
- **Foundation bank: up to three questions** for each kind of client *(script)*. NIST's outcomes here usually hold two or
  three practices: ask each one that matters, not only the first. A stored question that a person wrote or decided stays
  while there is room, unless it breaks another rule or is asked elsewhere: fix its wording, do not drop it to be short. A
  question for builders beyond the three is there only because their practice really differs.
- Never write a new question for a smaller point, to cover every word of a `why`, or to fill a number.

## Must fix, or minor (for the evaluator)

A **must-fix** finding fails the item. It names the question, quotes the words, and says what a client would misread, or
what would be asked wrongly or not at all:
1. **Who or where:** it asks who does it or where it is recorded, alone or added to another ask (A2).
2. **Two asks** in one question (A3).
3. **Checkbox:** "yes" or "we have a policy" answers it (A1).
4. **Wrong practice:** it misses the main practice of the `why` or outcome, asks something none of its sources ask, or
   asks another function's or area's practice (A4, A5).
5. **The wrong number of questions:** the main practice of a `why`, or of the outcome for users or for builders, is not
   asked; or, in the areas bank, a question asks only a smaller point, or is a second one on a row without being the
   exception. Quote it (A4, A16). A smaller point that nobody asks is never a finding, and in the foundation bank neither
   is a second or third question that the outcome or a suggested action supports.
6. **Asked twice,** or a shared question that does not fit all its rows (A6, A7).
7. **Wrong reader:** a user or a no-AI organisation reads about building AI or "your AI"; a general practice is asked of
   one role only; a producer detail or `needs_areas` is missing or wrong (A8 to A11).
8. **Not about AI,** or the CSF or External AI sheet asks it (A14).
9. **Not understandable:** a word points to nothing, a term is made up or team-internal, or the wrong sheet is named
   (A12, A15).

A **minor** finding is everything else that could read better while the client still answers correctly: awkward wording,
a spelling mistake, a better example, a missing or extra criticality frame, a suggested action with the wrong number. It
is a note and never fails the item.

## Worked examples (decided by the person)

**Who and where (A2)**
- "Who accepted the decision on the risk prioritization" (MEASURE 1.1) asks only who: no question.
- "Which roles are responsible for monitoring your AI, and where is that written down?" (GOVERN 1.5): no question.
- "Where are your rules for managing AI risk kept, and how do people come to know them?" (GOVERN 1.2) keeps only how
  people learn of the rules and their changes.
- "Which executive is accountable, and how is that shown?" (GOVERN 2.3) keeps how the accountability is shown when an AI
  system is approved.
- "Where is the basis for each answer kept for audit?" (MEASURE 2.9) hides a practice: the basis of each answer is kept
  for audit.
- "Who decides what is dealt with first?" (MAP 5.1, AI used without approval) hides one too: deciding what is dealt with
  first.

**Few questions (A16)**
- "Incidents involving tools are reported, contained, reviewed and shared with the server's operators" (MANAGE 4.3) is one
  question, on how such incidents are handled. Telling the operators is an example, not a second question.
- Switching an AI off, and the manual route that keeps the work running (MANAGE 2.4), are two: having the first without
  the second is a serious gap.

**One ask (A3)**
- What must stay confidential in the model, and what its API may expose (MAP 1.6): two questions.
- Which unapproved AI tools staff use, and what data goes into them (MAP 4.1): two. The data is asked in MEASURE 2.10.
- New tools approved, and unused ones retired (MANAGE 4.1): two asks. Approving is the main one; retiring may be left out.
- Decisions made on a wrong answer found, reviewed and reversed (MANAGE 2.3): one.

**Asked twice (A7)**
- How people learn of the AI risk policies (GOVERN 1.4) is already asked in GOVERN 1.2.
- Asking staff why they turn to unapproved AI (MAP 3.1) is already asked in MAP 5.2. MAP 3.1 asks only whether an approved
  tool meets that need.
- Correcting a wrong answer or decision (MEASURE 3.2) is already asked in MEASURE 3.3.
- The approval rule (GOVERN 1.2) and finding unapproved AI (MAP 4.1) are not a repeat: one is a rule, the other a
  practice.

**Readers (A8, A10)**
- "Which laws apply to your AI, and when do they change?" (GOVERN 1.1) is general practice: users and builders.
- An organisation with no AI is asked for its rule on whether staff may use AI tools and how staff learn of it (GOVERN
  1.2). Finding the tools is asked in MAP 4.1.
- Users are asked for a list of the AI they use, builders for a list of the models they build or tune (GOVERN 1.6). A user
  never reads the builder's wording.

**Function and area (A4, A5, A14)**
- Customer-facing AI after launch (MANAGE 4.1) asks how changes are planned and approved. Watching it for abuse is
  MEASURE 2.4.
- Code written by AI is marked as such (MAP 3.5). Who reviews it before it goes in is the CSF sheet's.
- Patching the servers a model runs on is general security. Checking how the model behaves after the update is about AI
  (MANAGE 4.1).
