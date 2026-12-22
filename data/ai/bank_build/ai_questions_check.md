# Check of the stored AI RMF questions against the rules

Temporary working paper (22 Dec 2026): what to fix in the banks so that they follow `prompts/ai_rmf_questions_rules.md`. The
person approved the rules, and decided: general practice is asked of users and builders, with separate wording where one
does not fit both; one question per mapping row, two only as an exception; the repeats merged in the rows are removed. It is deleted when
the questions are fixed. Nothing in the bank has been changed. "GOVERN 1.2 Q4" is question 4 of that subcategory in the bank.

How it was checked: a script found the "who" and "where" wording and compared the mapping, roles and building words. The
rest was read by one agent, question by question, against the rules, the mapping's `why` and the approved questionnaire
rows. No evaluator has run, so treat the parts marked *judgement* as suggestions.

## The count
- 362 questions: 121 foundation, 241 areas.
- **275 ask who does it or where it is recorded** (100 foundation, 175 areas).
- 290 need a change to their text, or go. For 201 of them the only change is deleting the "who" or "where" part.
- 67 need no change at all.

## 1. Who or where (A2): 275

| Kind | Count | Suggested fix | Example |
|---|---|---|---|
| Extra "who" or "where" at the end | 234 | Delete it. A script can propose this, and you see the result | MAP 1.6 Q1: delete "Who signs them off?" |
| The "who" hides a practice the mapping or the approved row asks | 28 | Turn it into the practice | MEASURE 2.8 Q1: "Who reviews these records for over-reliance?" becomes "..., and reviewed for over-reliance or misuse" |
| The question starts with "where" or "which executive" but holds a practice too | 11 | Keep only the practice | GOVERN 1.7 Q4: "How do the people it applies to learn of your procedure for retiring AI systems, and of its changes?" |
| Nothing but who or where | 2 | Remove. The approved rows already left them out | MEASURE 1.1 Q2, GOVERN 1.5 Q3 |

- **Hides a practice:** MAP 1.6 Q3; MAP 3.1 Q4; MAP 3.2 Q1, Q3, Q5; MAP 4.2 Q2; MAP 5.1 Q3, Q7; MEASURE 2.4 Q5; MEASURE 2.5 Q1, Q3; MEASURE 2.8 Q1, Q16; MEASURE 2.9 Q1; MEASURE 4.3 Q1; MANAGE 1.1 Q5; MANAGE 3.1 Q1, Q2, Q4; MANAGE 4.1 Q4; MANAGE 4.3 Q1, Q2, Q3, Q6, Q8, Q9, Q10, Q11.
- **Starts with where or which:** GOVERN 1.1 Q2; GOVERN 1.2 Q1; GOVERN 1.4 Q4; GOVERN 1.7 Q4; GOVERN 2.3 Q1, Q3; GOVERN 3.2 Q1; GOVERN 4.1 Q1; GOVERN 4.2 Q2, Q5; GOVERN 6.1 Q1.
- **Delete the end:** GOVERN 1.1 Q1, Q5; GOVERN 1.2 Q2, Q3, Q4, Q6; GOVERN 1.3 Q1, Q3, Q4; GOVERN 1.4 Q1, Q2; GOVERN 1.5 Q1, Q2, Q4; GOVERN 1.6 Q2; GOVERN 1.7 Q1; GOVERN 2.1 Q1, Q2, Q4; GOVERN 2.3 Q2; GOVERN 3.1 Q1, Q2, Q3, Q4; GOVERN 3.2 Q2, Q3; GOVERN 4.1 Q3, Q4, Q5; GOVERN 4.2 Q1, Q3, Q4, Q6; GOVERN 4.3 Q1, Q2, Q3, Q4, Q5, Q6, Q7; GOVERN 5.1 Q1, Q2, Q3, Q4, Q5; GOVERN 5.2 Q1, Q2, Q3, Q4; GOVERN 6.1 Q2, Q4; GOVERN 6.2 Q1; MAP 1.3 Q1, Q2; MAP 1.5 Q1, Q2; MAP 3.4 Q1, Q2, Q3, Q4, Q5, Q6; MEASURE 1.1 Q1, Q3; MEASURE 1.2 Q1, Q2, Q3, Q4; MEASURE 3.1 Q1, Q2, Q3, Q4; MEASURE 3.2 Q1, Q2, Q3; MEASURE 4.1 Q1, Q2, Q3; MANAGE 1.2 Q1, Q2; MANAGE 1.3 Q1, Q2; MANAGE 1.4 Q2, Q3, Q4; MANAGE 2.1 Q1, Q2; MAP 1.1 Q1, Q2, Q3, Q4, Q5, Q6, Q7; MAP 1.2 Q1; MAP 1.6 Q1, Q2, Q4, Q5, Q6, Q7, Q8, Q9, Q10, Q11; MAP 2.1 Q1; MAP 2.2 Q1, Q2, Q3, Q4, Q5, Q6, Q7, Q8, Q9, Q10; MAP 2.3 Q1, Q2, Q3; MAP 3.1 Q2, Q3, Q5; MAP 3.2 Q2; MAP 3.3 Q1, Q2, Q3, Q4, Q5, Q6, Q7; MAP 3.5 Q1, Q3, Q4, Q5, Q6; MAP 4.1 Q1, Q3, Q4, Q6, Q7, Q8, Q9, Q10, Q11; MAP 4.2 Q1, Q3, Q4, Q5, Q6, Q7, Q8, Q9, Q10; MAP 5.1 Q1, Q4, Q6; MEASURE 1.3 Q3; MEASURE 2.1 Q1, Q2; MEASURE 2.2 Q2; MEASURE 2.3 Q2, Q3; MEASURE 2.4 Q2, Q4, Q12; MEASURE 2.6 Q5; MEASURE 2.7 Q1, Q5, Q8, Q9; MEASURE 2.8 Q3, Q6, Q7, Q9, Q10, Q12, Q13, Q14, Q15; MEASURE 2.10 Q1, Q2, Q4, Q6, Q7, Q8, Q9; MEASURE 2.11 Q1; MEASURE 2.12 Q2; MEASURE 3.3 Q1, Q2, Q3, Q4, Q5; MANAGE 1.1 Q1, Q2, Q3, Q4, Q6; MANAGE 2.2 Q1, Q3, Q6, Q8, Q9, Q12, Q14; MANAGE 2.3 Q1, Q4, Q5, Q8; MANAGE 2.4 Q1, Q2, Q3, Q4, Q5, Q7, Q8, Q9, Q10, Q11; MANAGE 3.1 Q3, Q5, Q6; MANAGE 3.2 Q1, Q2, Q3; MANAGE 4.1 Q1, Q5, Q6, Q7; MANAGE 4.2 Q1, Q2, Q3; MANAGE 4.3 Q4, Q5.

Not counted: "who is told" (MANAGE 2.3 Q6), and "who can read" the logs or data (MEASURE 2.8 Q11, MEASURE 2.10 Q5), because these
are practices.

## 2. Two asks in one question (A3): 10

Suggested fix: split, or drop the part another question asks.

| Question | The two asks |
|---|---|
| GOVERN 1.2 Q5 | finding unapproved AI (asked in MAP 4.1) / the approval route for a new tool or user. Keep the second |
| GOVERN 1.3 Q2 | ratings made comparable / ratings revisited after a change |
| GOVERN 1.4 Q3 | what users of the model are told / whether it depends on the licence / how much is told |
| GOVERN 1.6 Q2 | adding AI you use / recording changes to models you build. One for users, one for builders |
| GOVERN 1.7 Q3 | what happens to a retired model's data / telling its users (asked in Q2) |
| GOVERN 2.2 Q1 | what the training covers / how it differs by role *(judgement)* |
| MANAGE 2.3 Q6 | tracing the models built on bad data / restoring clean data / telling those concerned |
| MANAGE 2.4 Q1 | thresholds that switch it off / the manual route that keeps work running |
| MANAGE 2.4 Q3 | switching off a supplier's AI / keeping the work running without it *(judgement)* |
| MANAGE 4.1 Q6 | approving new tools / retiring unused ones |

## 3. Asked twice (A7): 7

| Question | Already asked in | Decided by | Suggested fix |
|---|---|---|---|
| GOVERN 1.4 Q4 | GOVERN 1.2 Q1 | you, in the rows | remove |
| GOVERN 5.1 Q5 | GOVERN 5.2 Q4 | you, in the rows | remove |
| MEASURE 3.2 Q3 | MEASURE 3.3 Q2 and Q3 | you, in the rows | remove |
| MANAGE 4.3 Q5 | MEASURE 2.8 Q9 | you, in the rows and the mapping | remove |
| GOVERN 1.2 Q4 (no AI) | MAP 4.1 Q4 | you, in the rows | replace: see part 5 |
| MAP 3.1 Q4 | MAP 5.2 Q1 | you, in the rows | ask only whether an approved tool meets the need: the accepted mapping still has that row |
| MEASURE 2.8 Q4 | MAP 3.5 Q3 | the mapping: MEASURE 2.8 no longer asks it | remove |

## 4. Out of date since the mapping changed (A4): 21 subcategories

| Kind | Which | Suggested fix |
|---|---|---|
| Mapping row with no question: 7 | MAP 3.1 internal process; MAP 4.2 model; MAP 5.1 model building; MAP 5.1 test and tuning data; MEASURE 2.10 vendor AI; MANAGE 2.2 test and tuning data; MANAGE 2.3 input | write one |
| No row asks it any more: 6 | MAP 2.2 Q7; MAP 3.2 Q2; MEASURE 2.8 Q4; MANAGE 3.2 Q3; MANAGE 4.1 Q2; MANAGE 4.3 Q5 | remove (two are also in part 3) |
| The row now asks something else: 8 | MAP 5.1 Q5; MEASURE 2.5 Q3; MEASURE 2.10 Q2, Q5; MEASURE 3.3 Q4; MANAGE 1.1 Q2; MANAGE 3.1 Q4; MANAGE 4.1 Q1 | rewrite from the new `why` |
| The row now asks more | MAP 3.3 Q2; MAP 4.1 Q4, Q9; MAP 5.1 Q1, Q3; MEASURE 2.6 Q4; MEASURE 2.7 Q9; MANAGE 2.2 Q6, Q8, Q9, Q12; MANAGE 3.1 Q1; MANAGE 4.3 Q11 | add what is missing, as an example or as a question of its own |

The missing parts in the last line: MANAGE 2.2 the provider's no-retention settings (Q6), protecting the API against copying
(Q8), the asker's access rights and limits on bulk copying (Q9), what an agent keeps in memory (Q12); MANAGE 3.1 the right to audit; MANAGE 4.3
undoing what an agent changed; MAP 3.3 keeping secrets out of prompts; MAP 4.1 the access unapproved AI holds (Q4), what a tool
reaches outside (Q9); MAP 5.1 the process stopping without the AI (Q1), the access held (Q3); MEASURE 2.6 whether the limits told
to recipients match the tests; MEASURE 2.7 trust passed between agents.

## 5. Wrong reader (A8 to A10)

| Kind | Which | Suggested fix |
|---|---|---|
| A user reads about building AI: 3 | GOVERN 1.6 Q1, GOVERN 1.6 Q2, MEASURE 1.3 Q2 ("those who built or set up the system") | separate wording for users and builders; "those who set up the system" |
| The no-AI question on the rule for AI use is missing: 1 | GOVERN 1.2 | write it, in place of Q4. You decided on 7 Dec that these organisations are asked for their rule |
| General practice tagged for one role: 36 (35 users only, 1 builders only) | GOVERN 1.1 Q1, Q2, Q3; GOVERN 1.2 Q1, Q2, Q3, Q5; GOVERN 1.3 Q2; GOVERN 1.4 Q1, Q2; GOVERN 1.5 Q1, Q4; GOVERN 1.6 Q3; GOVERN 1.7 Q1, Q4; GOVERN 2.1 Q1, Q2, Q3; GOVERN 3.1 Q1; GOVERN 3.2 Q2; GOVERN 4.1 Q1, Q2, Q4; GOVERN 4.2 Q2; GOVERN 5.1 Q2; GOVERN 6.1 Q1, Q2; GOVERN 6.2 Q2; MAP 1.3 Q1, Q2; MAP 1.5 Q1; MAP 3.4 Q1, Q2; MEASURE 3.2 Q1; MANAGE 2.1 Q1, Q2 | tag it for both. The approved rows already show these to both |
| Producer detail missing: 1 | GOVERN 1.4 Q3 (licence, customers of the model) *(judgement)* | set `given_to_others` |

## 6. Another function's practice (A5): 6 *(judgement)*

MAP 4.2 Q4, Q6, Q7, Q8, Q10; MANAGE 2.2 Q1. The MAP 4.2 rows ask which controls are chosen, and the questions ask how things are protected or
blocked, which is MANAGE. MANAGE 2.2 Q1 asks how limits are set, which MAP 3.5 Q1 already asks. Suggested fix: use the
verb of the `why`, for example MAP 4.2 Q6: "How do you decide and write down which controls protect your training, tuning
and evaluation data ...?" The new MANAGE 2.2 row then asks whether they are applied.

## 7. Wording (A15) and general security (A14)

- **Must fix:** GOVERN 1.6 Q1 names the "AI systems" sheet, now called "AI usage". MAP 3.5 Q3 says "merged", a word you
  removed from the rows. GOVERN 1.4 Q3 "How much generic idea is given" is unclear.
- **Minor (spelling and grammar, in questions edited by hand):** GOVERN 1.2 Q5, GOVERN 1.6 Q2, GOVERN 1.7 Q2, MAP 1.3 Q4, MEASURE
  1.1 Q1.
- **General security:** MANAGE 4.1 Q7 asks about patching. Keep only the check of the model's behaviour after the update, as in
  the approved row.

## 8. In the approved rows, but no bank question asks it (A4)

You asked for these bullets, and they have no question behind them. Suggested fix: write one each.
- GOVERN 1.2, no AI: what the rule allows, how staff learn of it, how a new tool is approved, AI switched on inside software
  already used.
- GOVERN 1.5, builders: which models are monitored in use, and how often.
- GOVERN 6.2: the fallback when the organisation's own AI fails.
- MAP 2.1: the model's known security limits.
- MAP 2.3: data and content checked for tampering before use.

## Where each rule comes from

| Rule | Your decision | What I widened or added |
|---|---|---|
| A1 practice | Policies are asked by how people learn of them (rows, 21-22 Dec) | The rest is carried over from the generator prompt |
| A2 who, where | Yes: the latest rule. "How often" and "how people learn" stay | **Added:** a "who" that hides a practice becomes the practice (your rows for MEASURE 2.9 and MAP 5.1 did this). **Added:** "who is told" and "who may see it" count as practices |
| A3 one ask | Yes: you split MAP 1.6 Q7 and MAP 4.1 Q4, and the rows rule R12 | **Widened** from rows to questions. **Added:** the test "could a client do one and not the other" |
| A4 what the `why` asks | The mapping is yours | Carried over. **Added:** each practice in a `why` gets its own question |
| A5 functions | Your rows rule R6 and mapping rule M4 | **Widened** to questions. Stricter than R6, which lets a bullet follow its bank question |
| A6 sharing | - | Carried over |
| A7 asked twice | Six repeats you merged in the rows | **Widened:** the old rule looked only inside one subcategory |
| A8 readers | No building words for users (3-4 Dec). General bullets go to both (rows rule R7) | **Widened:** general *questions* go to both too. On 3 Dec you tagged many for users only; the rows, approved later, show them to both |
| A9 producer details, A11 `needs_areas` | You approved `needs_areas` with the foundation pilot (3 Dec) | Carried over |
| A10 no AI | They are asked for their rule on AI use (7 Dec) and about unapproved AI | **Added:** never "your AI" |
| A12 inventory | Users list the AI they use, builders their models (rows) | Carried over, with the new sheet name |
| A13 most critical first | - | Carried over. 157 area questions start with it, and no approved row for an area question shows it |
| A14 about AI | Code review is left to CSF PR.PS-06 (22 Dec) | The rest is carried over |
| A15 plain words | Established security terms are fine, "merge" is not (rows) | **Widened** to questions |
| A16 few questions | Your limits per group (3 Dec) | Carried over |
| Must fix or minor | The split comes from the rows and mapping harnesses | **Added:** a wrong suggested-action number and a missing criticality frame are now minor. They failed a question before |

