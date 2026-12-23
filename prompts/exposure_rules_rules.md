# Exposure rules: how to write one

An entry says: when a client gave this answer, a gap in these protections does more harm, or matters for this reason. It has a `name`, a
condition (`when`) and `effects` (`protections`, a `reason`, sometimes a `change`). It is applied on top of each protection's profile:
`directness` (`through_others`, `with_another`, `by_itself`) and `reach` (`inside`, `outside`, `irreversible`). *(script)*: already checked by a
script, do not judge it.

**E1. The condition is an answer the client gave,** and holds exactly when the `name` is true: none too wide, none missing. Any one clause
is enough, unless under `all`. One entry per AI usage; only `regulated` and `governance` are not AI usages. What is true for every client
belongs in the category profile.

**E2. The right protections:** each one, by its own NIST text, is made worse or explained by this answer.

**E3. Raise, or only explain.**
- **Raise** (`change`) only when the answer changes how a gap leads to harm: one control fewer has to fail (`directness`), or the harm
  itself reaches further (`reach`).
- **Only explain** when the harm works the same way, or the profile is already at that value. Never lower.

**E4. `worst_case`** is set only by `ai_holds_ip`: data to 4, on its own protections. A knowledge graph, RAG index, model or model host
gathers the client's data in one place, and that is IP also for a client that only uses AI.

**E5. AI that reaches systems or data** (agents, MCP tools, RAG): PR.AA and PR.DS are already `by_itself` and `irreversible`: only explain. A
third-party MCP server is also a supplier; RAG is not.

**E6. The reason** is one plain sentence the client reads: what goes wrong with **this** AI usage and **these** protections, true of each,
and enough to justify a raise. No framework codes *(script)*.

**E7. No repeats.** A protection may be in several entries, each with its own reason; the same reason in other words is a repeat.

**E8. The governance entry has no effects:** judge only its name and condition.

## Hard cases
- Shadow AI raises DE.CM-01, 03, 06 and 09 to `irreversible`: data pasted into it cannot be recalled. It only explains ID.AM-02, ID.AM-03,
  PR.AT-01 and GOVERN 1.6.
- Agents and MCP raise GV.SC-06, GV.SC-07 and GOVERN 6.1 to `with_another`: a supplier nobody checked, connected to the systems.
- Model hosting raises PR.PS-01 to `by_itself` and `irreversible`: an open endpoint gives the IP away with no other control failing. It
  holds only for a client that hosts a model, not for a RAG index in its own cloud.
- `ai_holds_ip` includes `hosting`, a RAG index and a knowledge graph, and covers PR.PS-01.
- `regulated` only explains PR.AA-02.
- No entry for code generation or for a model given to others: other answers and profiles cover them.
