# The rules of the AI RMF mapping

Both agents read this file. The drafter writes mapping rows by these rules, and the evaluator checks rows against
them. A person decided the rules. A script already checks the parts marked *(script)*, so do not judge those.

The mapping says which NIST AI RMF subcategories check each AI area, and why. Questions are written later from each
row's `why`, so a wrong row puts a question in the wrong place, and a missing row leaves part of the area unasked.

- **One item** is one AI area in one function (for example Agent, MANAGE): all its rows, or one `no_question` reason.
- **A row** is a subcategory, its `why`, and sometimes `also_covers`.
- The area's `scope` and `threat` are a person's decision. Never argue with them.

## The rules

**M1. Only what checks this area.** A row is there because an assessor could ask how the organisation handles this
area under that outcome.
- What the `scope` gives to another area is mapped there, not here.
- There is no target number of rows. A narrow area may need few, a broad one many.
- A subcategory may be in many areas, each with that area's own reason.

**M2. One home for each practice.** The areas divide the work like this:
- **Output:** testing whether answers are accurate, consistent and unbiased, for everyone, also for those who build a
  model. No other area tests answers.
- **Model:** the model as something of value: theft, copying, extraction, tampering. Not how good its answers are.
- **Model building:** the activity: base models and components chosen, building, release, withdrawal.
- **Test, tuning and evaluation data:** the data and the test harness as things to protect and to keep valid.
- **Usage areas** (internal process, customer-facing, code generation, vendor AI): how people use and depend on the AI,
  not whether the answer is right.
- **Code generation:** only the AI-specific part. The secure development life cycle (review, testing, scanning, known
  vulnerabilities, separate environments) is asked in the CSF sheet, PR.PS-06, and applies to AI-written code like any
  other code.
- **Invisible AI usage:** AI used inside without approval. AI outside the organisation is asked in the External AI
  sheet.
- **Vendor AI:** AI that a supplier runs on the organisation's data, or lets act on its systems.

**M3. GOVERN and the foundation are never mapped** *(script: the ids)*. Whether a policy, role or approval rule exists
is asked once for the organisation. Using one on this area is a row: granting a tool its access is MANAGE, not GOVERN.

**M4. The `why` asks what its own subcategory asks.** Test it against NIST's outcome:
- **MAP:** known and written down: purpose, reach, components, limits, risks, and which controls are chosen.
- **MEASURE:** tested, evaluated, monitored or logged.
- **MANAGE:** acted on: controls applied, switched off, recovered, communicated.

Pairs that are easy to mix up:

| One asks | The other asks |
|---|---|
| MAP 1.6: what is required and agreed before use | MAP 3.3: what it may touch and be used for |
| MAP 3.3: the limit | MAP 4.2: the controls chosen to keep to it |
| MAP 4.1: what it is made of, with technology and legal risks | MAP 4.2: the controls for those parts |
| MAP 2.3: how the tests are designed, before testing | MEASURE 2.1: what was actually tested with |
| MEASURE 2.1: what was tested with | MEASURE 2.13: whether the tests catch problems |
| MEASURE 2.4: watched in use | MEASURE 2.10: the privacy risk examined |
| MEASURE 2.4: a change is detected | MANAGE 3.1: a third party is reviewed again, and a decision is made |
| MANAGE 2.4: stopped quickly | MANAGE 2.3: recovered from afterwards |

**M5. The `why` is specific.** One or two plain sentences that name what is checked for this area. If it would read the
same for any area, it is not a reason. It may name who is responsible where the outcome asks it (MANAGE 2.4).

**M6. One row, one thing; no practice twice.** Two rows of an area never ask the same practice, in the same or other
words, also across functions.
- When two rows overlap, keep one and move what the other adds into its `why`, or give each only its own part.
- Using the same reports, feedback or logs for the same purpose in two rows is one practice, also when one row adds another
  source.
- **One row rates the harm** *(script)*. MAP 5.1 (likelihood and size of harm) and MAP 3.2 (cost of errors) are one rating: one
  row, with the other in `also_covers`.
- **Purpose and business value are one row:** MAP 1.1, with MAP 1.4 in `also_covers`. MAP 3.1 (the benefit weighed
  against the harm) is a separate row.

**M7. `also_covers` is true.** It names a subcategory whose practice this row's `why` really asks, so that it needs no
row of its own. It never names a row of the same area *(script)*.

**M8. Nothing is missing.** Go through every subcategory given, not only the obvious ones (security, privacy, logging,
switching off): requirements, intended use, benefits, failing safely, performance in real conditions, and feedback
from the people affected count as much.
- The required checks are met *(script)*: an audit trail and incident handling in every area; for Output also
  accuracy, monitoring and documented tests.
- A function with no fitting subcategory has a `no_question` reason that is true.

**M9. Every part of the threat is handled.** Take the area's `threat` part by part. Each part is **known** (MAP),
**rated** (MAP), **checked** (MEASURE) and **controlled** (MANAGE), where the function has an outcome for it. Knowing
and rating a risk is not enough: something must act on it. A way of attack or failure that the threat names is checked by
testing or watching for it: a log that lets people trace it afterwards does not check it. A case the threat calls critical is controlled more
strictly than the rest. A part that the CSF sheet or another area already handles (M2) is not missing here.

**M10. The same for every client.** No row depends on a sector, an organisation's size or how one client works.

## Must fix, or minor (for the evaluator)

A **must-fix** finding fails the item. It names the subcategory, quotes the words, and says what would be asked wrongly
or not at all:
1. **Wrong area:** the row belongs to another area, to the CSF sheet or to External AI (M1, M2).
2. **Not specific:** the `why` fits any area, or the row only fills a function (M1, M5).
3. **Wrong subcategory:** the `why` asks what another subcategory asks, or only whether a policy, role or approval rule
   exists (M3, M4).
4. **Asked twice:** two rows of the area ask the same practice (M6).
5. **Also covers is false:** the `why` does not ask what the named subcategory asks (M7).
6. **A row is missing,** or a `no_question` reason is not true. Name the subcategory and what nobody would be asked (M8).
7. **A part of the threat is not handled** by this function though it has an outcome for it. Quote that part (M9).

Before failing 6 or 7, look at the area's rows in the other functions, at `also_covers` and at M2: what is asked there
is not missing.

A **minor** finding is everything else that could read better: smoother wording, a better example, one more detail in a
`why`, a scope or threat that seems too narrow. It is a note and never fails the item.

## Worked examples (decided by the person)

- **Vendor AI, a supplier's change** is five rows, not one: notice is required (MAP 1.6), what was not notified is
  detected (MEASURE 2.4), the supplier is reviewed and a decision made (MANAGE 3.1), the feature is stopped (MANAGE 2.4),
  the incident is handled (MANAGE 4.3) (M4, M6).
- **Vendor AI, MANAGE 3.1** has a set review cycle, shorter than for software without AI, and a right to audit. "Monitored
  regularly for changes" repeated MEASURE 2.4 (M4, M6).
- **Vendor AI, MAP 4.1** was a list of every vendor risk. It keeps only the model provider, the terms, IP and what happens
  if the feature fails; security, retention and training were already asked by other rows (M6).
- **Input, MEASURE 2.10** described monitoring. It now asks which personal data reaches the model and whether that is
  allowed; the monitoring moved to MEASURE 2.4 (M4).
- **Agent, MAP 4.2** repeated the inventory of MAP 4.1. It now asks the controls for the components: approved versions,
  integrity checks, isolation (M4, M6).
- **MCP / tools:** the threat names servers on the machines of people with privileged access. Rows recorded and rated
  it, but nothing controlled it. MANAGE 2.2 now holds those servers to stricter controls (M9).
- **Test, tuning and evaluation data, MANAGE 2.4** was missing: MANAGE 2.3 cleaned up afterwards, but nothing pulled a
  bad dataset out quickly (M8).
- **Test, tuning and evaluation data, MANAGE 2.3** said it also covers MANAGE 4.3 but told only the model owners. It now
  tells the users and the people whose data it was too (M7).
- **Hosting, MAP 1.4** is a row of its own: the business case for running the model on own servers instead of a
  provider's API. MAP 1.1 there asks where it runs and who calls it (M6).
- **Customer-facing, MAP 3.1** stays beside MAP 1.1: the benefit to the customer is not the value to the business (M6).
- **Output, MEASURE 4.2** stays beside the automatic checks: experts judge answers that look right and are wrong (M6).
- **Internal process and customer-facing:** the business comes to depend on the AI, so a manual or backup route is
  tested (MEASURE 2.6) and used when the AI is switched off (MANAGE 2.4) (M9).
- **Code generation** has no row rating the harm of unsafe code: the secure development life cycle takes care of it. A
  package the AI invented is asked here; scanning packages for known vulnerabilities is not (M2, M9).
- **Telling people that AI is involved** is asked under MEASURE 2.8 with the logging, not as a row of its own (M4).
