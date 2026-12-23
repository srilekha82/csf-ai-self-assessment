# Category profile rules

A profile says how a gap in one CSF 2.0 or AI RMF category leads to harm: its facts, its client sentence (`line`) and the exceptions of
its subcategories. Scoring lowers the client's worst case by `directness` (`by_itself` 0, `with_another` 1, `through_others` 2) and caps
it by `reach` (`inside` Medium, `outside` High, `irreversible` no cap). *(script)*: already checked by a script, do not judge it.

**P1. The same for every client.** Nothing that depends on a sector, an answer or the AI a client uses.

**P2. Impacts:** what a gap here can harm: `data`, `operations`, `people`, `assets`. A category that touches nothing directly but weakens
every area lists all four (governance, risk assessment, improvement, training, incident management). List operations wherever it
is true, also beside assets.

**P3. Directness.** This outcome is missing: what else has to fail before harm happens?
- `by_itself`: nothing. `with_another`: one other control. `through_others`: the outcome only shapes other controls (policy, strategy,
  improvement).
- Only **controls** count. Events do not: an attacker trying, a disk failing, a flood, a person's mistake and, in Respond and Recover,
  the incident itself.

**P4. Harm,** for `by_itself` only *(script)*: `lets_in` (Protect); `continues`: harm already there goes on (respond, recover, report);
`continues_unseen`: nobody notices (watching, analysis).

**P5. Reach.** Who is directly affected?
- `by_itself`: the reach of the harm. `outside` when it reaches customers, partners or the public and can be put right (an outage, a
  late notice); `irreversible` when it cannot be undone (leaked data, harm to life, destroyed equipment).
- Others: what the outcome works on. The organisation's own knowledge, decisions, plans, people or coordination is `inside`; systems,
  data, services or communications that customers and partners rely on is `outside`.
- Not counted: harm that comes later through other controls, and a fine or lost certification.

**P6. The line** is one plain sentence, "If <the gap>, <what happens>", that fits the category and its facts.
- CSF lines say why the category matters more now that attackers, staff and systems use AI, where that is true.
- `{data}`, `{operations}`, `{people}`: only for an impact protected *(script)*. It reads right with every filling: `{operations}` may become
  "your customer service", `{people}` "your staff".
- No framework codes, no scoring terms ("reach"), no specialist words.

**P7. Exceptions:** only when the subcategory's **own NIST text** clearly gives another answer to a test. Being close to the line is not
enough. It changes only the facts that differ, or adds impacts (`add_impacts`). Its reason explains that change to a client in plain
words, with no codes *(script)*.

**P8. The two frameworks agree** on the same kind of practice. GOVERN is like Govern; MAP like Identify, but MAP 1 is organisation-level:
`through_others`. Most of MEASURE is knowledge others act on; monitoring, responding and switching off follow Detect, Respond and
Recover. A difference needs a reason in the text: GOVERN 6 has people and GV.SC does not, because a vendor's model can harm people
directly.

**P9. Ceilings:** move a category's highest possible priority only if the tests require it *(script: shows it; a person decides)*.

## Hard cases
- PR.DS-11, backups: a failed disk is an event, so `by_itself`; operations are added, because systems cannot be brought back either.
- ID.AM: an unknown server is breached only if network protection fails too: `with_another`, `inside`.
- DE.CM, DE.AE: `by_itself`, `continues_unseen`, `outside`: they limit how long harm goes on, so not irreversible. DE.CM-02 (physical) is an
  exception: people and `irreversible`.
- PR.IR-03, PR.IR-04: `outside`: an outage can be put right. Harm to life is the people impact, not reach.
- PR.AT-01: `by_itself`, `outside`: with AI-made phishing and faked calls, one mistake can be enough.
- RC.RP-03: `with_another`: harm only if backup protection failed too.
- MEASURE 2.11, bias: `by_itself`, `continues_unseen`: nothing else catches it. MEASURE 2.2: people only.
- Right as they are, though close: ID.RA-05, ID.RA-06, PR.PS-01, PR.PS-02, PR.PS-04, DE.AE-03, DE.AE-04, RS.MA-02, RS.MI-01,
  MEASURE 2.6, MANAGE 2.4.
