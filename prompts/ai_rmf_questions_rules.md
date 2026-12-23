# AI RMF question rules

- **Areas bank:** written from the `why` of each mapping row. **Foundation bank:** asked once for the organisation, written from
  NIST's outcome. A `why` is decided: never question it.
- **User** (`consumer`): uses AI others built. **Builder** (`producer`): builds or tunes its own model. `none`: no AI.
- Most questions become one point a client ticks.

**A1. Ask how it is done,** how often, or what happens when. "Yes" or "we have a policy" never answers it. A policy is asked by how
people learn of it and of its changes.

**A2. Ask the main practice.** Nothing that neither the `why`, the outcome nor a cited suggested action asks, and nothing the
area's `scope` gives to another area.
- Areas bank: the main practice of every row's `why`, for every role its area allows *(script: that a question names the row)*.
- Foundation bank: the main practices of the outcome, for users and for builders.
- Smaller points become examples or are left out.

**A3. Each function asks its own kind.** GOVERN: a policy, process, forum, role or method exists and works. MAP: known, chosen, set or
written down. MEASURE: tested, evaluated, monitored or logged. MANAGE: applied, acted on, switched off, recovered, told. The
verb of the `why` decides: a MAP row whose `why` says a control is applied may ask that.

**A4. How many.**
- Areas bank: one per row. A second only when the `why` holds another practice whose absence would be a serious gap (switching
  an AI off, and keeping the work running without it). Never three *(script)*.
- Foundation bank: up to three per kind of client *(script)*, one for each practice that matters. More for builders only when
  their practice really differs.
- A stored question a person decided stays unless it breaks a rule: fix its wording, do not drop it to be short.

**A5. Share one question between areas** that check the same practice. It names no area, reads right for a client with only one of
them, and asks only what all its rows ask.

**A6. Not a repeat** (S3): GOVERN asks for a rule and MANAGE how it is applied; one question for users and one for builders on the same
practice.

**A7. Each role reads only what fits it.**
- A user or an organisation with no AI never reads about building, training, tuning or releasing AI, not even as one of two
  options *(script: the clearest words)*. A supplier training on the client's data, and staff training, are fine.
- General practice is asked of both, in words that fit both; else write one for each. For users only: AI bought or used from
  others, or when builders have their own version.
- `none` asks two things only: the rule on whether staff may use AI, and finding and handling AI used without approval. Never
  "your AI" *(script)*: "AI tools staff use without approval".

**A8. Producer details** are set only when the whole question depends on them, and always then. `given_to_others`: licences,
customers of the model, withdrawing a release. `built_on_existing_model`: watching a base model. A base model as one example
needs neither. `needs_areas` (foundation bank): only when the question makes sense just for some ways of using AI.

**A9. The AI inventory** (GOVERN 1.6) is the one question that asks for a list, and names the sheet in the input. Users list the AI they
use, builders the models they build or tune. Everything else about a system is a column there.

**A10. Once for all systems, most critical first** (areas bank). Never "for each AI system". Start with the `criticality_frame`,
unless the input lets the area leave it out. Never for AI used without approval. For a builder's own model: "for the models
behind your most critical AI systems".

**A11. About AI.** A question that reads the same without the AI is general security, which the CSF sheet asks (patching, access,
logging, incident response, code review). AI outside the organisation is asked in the External AI sheet.

## Hard cases
- What must stay confidential in the model, and what its API may expose: two asks. Tools approved, and unused ones retired: two
  asks; retiring may be left out. Wrong decisions found, reviewed and reversed: one.
- "Which roles are responsible, and where is that written down?" asks only who and where: no question. "Where is the basis for
  each answer kept for audit?" hides a practice: the basis is kept for audit.
- "Incidents are reported, contained, reviewed and shared with the server's operators" is one question; telling the operators is
  an example.
- Code written by AI is marked as such: about AI. Who reviews it is the CSF sheet's.
- Patching the servers a model runs on is general security. How the model behaves after the update is about AI.
