# The rules of a category profile

Both agents read this file. The drafter writes profiles by these rules, and the evaluator checks profiles against
them. A person decided the rules, except those marked *(proposed)*. A script already checks the parts marked
*(script)*, so do not judge those.

A profile says how a gap in one CSF 2.0 or AI RMF category leads to harm. It is the same for every client. One item is
one category: its facts, its client sentence (`line`) and the exceptions of its subcategories. Scoring starts from the
client's own worst case per impact (1 to 4) and lets the profile lower it:

`severity = max(1, min(worst case - directness step, reach cap))`, for each impact; the highest is the priority.

| Fact | Value | Effect |
|---|---|---|
| `directness` | `by_itself` / `with_another` / `through_others` | 0 / 1 / 2 levels down |
| `reach` | `inside` / `outside` / `irreversible` | at most Medium / at most High / no cap |

## The rules

**P1. The same for every client.** A profile never depends on a sector, a client's answers or the AI a client uses.
What only some clients' answers make worse is an exposure rule, not a profile.

**P2. Impacts** are what a gap in this category can harm: `data`, `operations`, `people`, `assets`.
- A category that touches nothing directly but weakens every area lists all four: governance, risk assessment,
  improvement, training, incident management. Directness and reach keep it low, not a short list of impacts.
- List operations wherever it is true, also beside assets. (Assets is never rated below operations, so this changes no
  priority, but the client sentence may then name it.)

**P3. Directness.** Start from "this outcome is missing" and ask only: what else has to fail before harm happens?
- `by_itself`: nothing else. The gap lets harm in, or lets harm continue.
- `with_another`: one other control has to fail too.
- `through_others`: the outcome only shapes other controls (policy, strategy, improvement).
- "Another failure" means another **control**. Events do not count: an attacker trying, a disk failing, a flood, a
  person's mistake and, in Respond and Recover, the incident itself.
- The dependency tree (what to build first) is a different question. Never use it to set directness.

**P4. Harm** is given for `by_itself` only *(script)*, and says how the gap acts:
- `lets_in`: it lets harm in (Protect);
- `continues`: harm already there goes on (respond, recover, report);
- `continues_unseen`: harm goes on and nobody notices (watching, analysis).

**P5. Reach.** Who is directly affected when this outcome is missing?
- `by_itself` rows take the reach of the harm they let in or let continue: `outside` when it reaches customers,
  partners or the public and can be put right (an outage, a late notice); `irreversible` when it cannot be undone
  (leaked data, harm to life, destroyed equipment).
- Other rows are judged on what the outcome itself works on. The organisation's own knowledge, decisions, plans,
  people or coordination is `inside`. Systems, data, services or communications that customers and partners rely on
  is `outside`.
- Harm that comes later, through other controls, counts against those controls.
- A fine or a lost certification falls on the organisation, so it is not `outside`.

**P6. The client sentence** (`line`) is one plain sentence: "If <the gap>, <what happens>."
- It says what goes wrong for this category, and fits the profile's impacts, directness and harm.
- CSF lines say why the category matters more now that attackers, and the client's own staff and systems, use AI,
  where that is true.
- `{data}`, `{operations}` and `{people}` are filled with the client's own words, only for an impact the category
  protects *(script)*. The sentence must read correctly with every filling: `{operations}` may become "your customer
  service", `{people}` "your staff".
- Plain words for a reader who is not a security specialist. No framework codes, no scoring terms ("reach",
  "with another failure").

**P7. Exceptions.** Every subcategory takes its category's profile. An exception exists only when the subcategory's
**own NIST text** gives a different answer to one of the tests above.
- It changes only the facts that differ (`directness`, `harm`, `reach`, `impacts`), or adds impacts (`add_impacts`).
- It always has a reason *(script: there is one)*, and the reason explains the fact that was changed.
- Being close to the line is not enough: an exception is made only when the category's result is clearly wrong.
- *(proposed)* The reason is shown to the client in the report, so it explains itself in plain words. "Like PR.AT-02"
  explains nothing to a client. Name what is alike instead.

**P8. The two frameworks agree.** The same kind of practice gets the same answer in CSF and AI RMF:
- GOVERN is like CSF Govern: policy, roles, culture.
- MAP is like Identify: knowledge about each AI system. MAP 1 is organisation-level, so it is `through_others`.
- Most of MEASURE is evaluation: knowledge others act on. Only rows that let harm continue by themselves are
  `by_itself`. Doing (monitoring, responding, switching off) follows Detect, Respond and Recover.
- A difference needs a reason in the text. GOVERN 6 includes people and GV.SC does not, because a vendor's model can
  harm people directly, for example through biased decisions.

**P9. Ceilings are decided on purpose.** `inside` rows stop at Medium for every client. AI RMF rows stop at High. A
draft may move a category's highest possible priority only if the tests above require it. *(script: shows the old and
new ceiling; a person decides.)*

## Must fix, or minor (for the evaluator)

A **must-fix** finding fails the item. It quotes the value or words, and says which test gives another answer:
1. **Impacts:** one the gap cannot harm is listed, or one it clearly harms is missing (P2).
2. **Directness:** the test gives another value; an event was counted as a control (P3).
3. **Harm:** the way the gap acts does not fit (P4).
4. **Reach:** the test gives another value; later harm or a fine was counted (P5).
5. **The line:** it contradicts the profile, does not fit the category, reads wrongly once filled in, or uses jargon,
   codes or scoring terms (P6).
6. **Exceptions:** one is missing where the subcategory's text clearly differs; one is not supported by that text; or
   its reason does not explain the change (P7).
7. **Consistent:** the same kind of practice is answered differently in the other framework, with no reason in the
   text (P8).

A **minor** finding is everything else that could read better: a clearer example, smoother wording, a close call where
both answers are defensible. It is a note and never fails the item.

## Worked examples (decided by the person)

- **PR.DS-11, backups:** without them a failed disk loses the data. The disk failing is an event, so the gap is
  `by_itself` (P3). It adds operations, because systems cannot be brought back either (P7).
- **ID.AM, unknown assets:** an unknown server is breached only if an attacker also gets past network protection, so
  `with_another`. It is knowledge, so `inside` (P3, P5).
- **DE.CM and DE.AE:** they do not let harm in, but without them it goes on unseen: `by_itself`, `continues_unseen`,
  `outside`. Not irreversible, because they limit how long harm goes on (P4, P5).
- **DE.CM-02, physical monitoring:** an exception, adding people and `irreversible`: an unnoticed intruder at a site can
  harm people or destroy equipment (P7).
- **PR.IR-03 and PR.IR-04:** `outside`, unlike the rest of PR.IR: an outage can be put right. Harm to life from an
  outage is the people impact, not reach (P5).
- **PR.AT-01, staff training:** `by_itself` and `outside`: with AI-made phishing and faked calls, one mistake can be
  enough (P7).
- **RC.RP-03, backups checked before restoring:** `with_another`: harm only if the backup was already corrupted, so
  backup protection failed too (P3).
- **MEASURE 2.11, bias:** `by_itself`, `continues_unseen`: ordinary monitoring and the people affected do not see bias,
  so nothing else catches it (P3, P7).
- **MEASURE 2.2, people in tests:** impacts are people only: they are harmed directly if not protected (P2, P7).
- **DE.CM and RS.MI list operations,** and their lines name `{operations}`. This replaces the design's table, which
  left it out (P2).
- **Left as they are, though close to the line:** ID.RA-05 and ID.RA-06, PR.PS-01, PR.PS-02, PR.PS-04, DE.AE-03,
  DE.AE-04, RS.MA-02, RS.MI-01, MEASURE 2.6, MANAGE 2.4. The present answer is not a mistake (P7).
