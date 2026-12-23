# AI RMF mapping rules

The mapping says which AI RMF subcategories check each AI area, and why. A question is written later from each `why`. One item is
one area in one function: its rows, or a `no_question` reason. The area's `scope` and `threat` are decided: never question them.
*(script)*: already checked by a script, do not judge it.

**M1. Only what checks this area:** an assessor could ask how the organisation handles this area under that outcome. What the
`scope` gives to another area goes there. No target number of rows.

**M2. One home for each practice.**
- **Output:** whether answers are accurate, consistent and unbiased, also for a model the organisation builds. No other area tests
  answers.
- **Model:** the model as something of value: theft, copying, extraction, tampering.
- **Model building:** base models and components chosen, building, release, withdrawal.
- **Test, tuning and evaluation data:** the data and the test harness, protected and kept valid.
- **Usage areas** (internal process, customer-facing, code generation, vendor AI): how people use and depend on the AI, not whether
  the answer is right.
- **Code generation:** only what is special to AI. Review, testing, scanning and known vulnerabilities are the CSF sheet's. A
  package the AI invented is asked here.
- **Invisible AI usage:** AI used inside without approval. AI outside is the External AI sheet's.
- **Vendor AI:** AI a supplier runs on the organisation's data, or lets act on its systems.

**M3. GOVERN and the foundation are never mapped** *(script: the ids)*. Whether a policy, role or approval rule exists is asked once.
Using one on this area is a row: granting a tool its access is MANAGE.

**M4. The `why` asks what its own subcategory asks.** MAP: known and written down (purpose, reach, components, limits, risks, controls
chosen). MEASURE: tested, evaluated, monitored or logged. MANAGE: controls applied, switched off, recovered, communicated. Easy
to mix up:

| One asks | The other asks |
|---|---|
| MAP 1.6: what is required and agreed before use | MAP 3.3: what it may touch and be used for |
| MAP 3.3: the limit | MAP 4.2: the controls chosen to keep to it |
| MAP 4.1: what it is made of, with technology and legal risks | MAP 4.2: the controls for those parts |
| MAP 2.3: how the tests are designed | MEASURE 2.1: what was actually tested with |
| MEASURE 2.1: what was tested with | MEASURE 2.13: whether the tests catch problems |
| MEASURE 2.4: watched in use | MEASURE 2.10: the privacy risk examined |
| MEASURE 2.4: a change is detected | MANAGE 3.1: a third party is reviewed again, and a decision is made |
| MANAGE 2.4: stopped quickly | MANAGE 2.3: recovered from afterwards |

**M5. The `why` is specific:** one or two plain sentences on what is checked for this area. If it would read the same for any area, it
is not a reason.

**M6. No practice twice** in the area, also in other words or across functions. When two rows overlap, keep one, or give each its own
part. The same reports or logs used for the same purpose are one practice. The same topic at another step is not a repeat.
- MAP 5.1 and MAP 3.2 are one rating of the harm: one row, the other in `also_covers` *(script)*.
- MAP 1.1 and MAP 1.4 (purpose, business value) are one row, unless each has its own content (Hosting: the case for own servers).
  MAP 3.1 (the benefit weighed against the harm) stays separate.

**M7. `also_covers` is true:** this row's `why` really asks that subcategory's practice.

**M8. Nothing is missing.** Go through every subcategory given, also requirements, intended use, benefits, failing safely, performance
in real conditions and feedback from the people affected. A `no_question` reason is true. The required checks: *(script)*.

**M9. Every part of the threat is handled:** known and rated (MAP), checked (MEASURE) and controlled (MANAGE), where the function has an
outcome for it. Knowing a risk does not control it. A log for tracing afterwards does not check for an attack. What the threat calls
critical is controlled more strictly. What M2 gives elsewhere is not missing.

**M10. The same for every client:** no sector, size or way one client works.

## Hard cases
- A supplier's change is five rows: notice required (MAP 1.6), detected (MEASURE 2.4), reviewed and decided (MANAGE 3.1), stopped
  (MANAGE 2.4), handled as an incident (MANAGE 4.3).
- MAP 4.1 is not a list of every risk: only what no other row asks.
- The business depends on the AI: the backup route is tested (MEASURE 2.6) and used when the AI is off (MANAGE 2.4).
- Output, MEASURE 4.2 (experts judge answers that look right and are wrong) stays beside the automatic checks.
- Code generation has no row rating the harm of unsafe code.
- Telling people that AI is involved is asked under MEASURE 2.8, not as its own row.
