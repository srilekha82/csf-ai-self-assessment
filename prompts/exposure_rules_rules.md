# The rules of an exposure rule

Both agents read this file. The drafter writes exposure rules by these rules, and the evaluator checks them against
them. A person decided the rules. A script already checks the parts marked *(script)*, so do not judge those.

An exposure rule says: when a client gave this answer, a gap in these protections does more harm, or matters for this
reason. One item is one entry: a `name`, a condition (`when`) and its `effects`. Each effect names `protections` (CSF or
AI RMF subcategories), a `reason`, and sometimes a `change`.

Rules are applied on top of the category profiles, which already say how directly a gap leads to harm (`directness`:
`through_others`, `with_another`, `by_itself`) and how far it reaches (`reach`: `inside`, `outside`, `irreversible`).
The profile of each protection is in the input.

## The rules

**E1. The condition is an answer the client gave.** It uses the intake or the AI usage sheet, never a guess.
- An entry with no condition is refused *(script)*. What is true for every client belongs in the category profile.
- The clauses hold exactly when the `name` is true: none too wide, none missing. Any one clause is enough, unless they
  are under `all`.
- Exposure comes from **what AI the client uses**, one entry per AI usage. Only two entries are not AI usages:
  `regulated` and `governance`.

**E2. The right protections.** Each one, if missing, is made worse or explained by this answer, going by its own NIST
text. Name the subcategories, not every one in the category.

**E3. Raise, or only explain.**
- **Raise** (`change`) only when the answer changes how a gap leads to harm: one control fewer has to fail
  (`directness`), or the harm itself now reaches further (`reach`), by the same tests as the category profiles.
- **Only explain** (a reason, no `change`) when the answer shows why the protection matters but the harm works the same
  way, or when the profile is already at that value.
- A rule never lowers. A raise that does nothing on today's profile is flagged *(script)*.

**E4. Never past the client's worst case.** There is one exception: `ai_holds_ip` sets the data worst case to 4, on its
own protections only. A knowledge graph, RAG index, model or model host gathers the client's data in one place, and
that is IP even for a client that only uses AI. No other entry may set `worst_case`.

**E5. AI that reaches systems or data** (agents, MCP tools, RAG):
- For access and data (PR.AA, PR.DS) the profile is already `by_itself` and `irreversible`, so these are reason only.
- The supply-chain side of MCP is separate: a third-party server is a supplier. RAG is a way to reach data, not
  third-party software, so it has no supply-chain effect.

**E6. The reason** is one plain sentence the client reads in the report.
- It says what goes wrong with **this** AI usage and **these** protections. "AI increases risk" is not a reason.
- It fits every protection it is given to, and it justifies the raise when there is one.
- No framework codes ("DE.CM-06") in it *(script)*: say it in words.

**E7. Overlap is fine; repeats are not.** Entries cut across the same protections on purpose. The same protection may be
in several entries when each gives its own reason. Two entries giving the same reason, in the same or other words, for
the same protection is a repeat.

**E8. The governance entry has no effects.** Its condition is used by the scoring rules (Govern priority and the minimum
target). Judge only its name and condition; the other checks are n/a.

## Must fix, or minor (for the evaluator)

A **must-fix** finding fails the item. It quotes the value or words, and says what would be scored or read wrongly:
1. **Condition:** a clause does not match the name, is too wide, or one the inputs offer is missing (E1).
2. **Protections:** one is unrelated to this answer, or one that clearly belongs is missing (E2).
3. **Raise or explain:** a raise the tests do not support, a raise that should be there and is not, or a `worst_case`
   outside `ai_holds_ip` (E3, E4, E5).
4. **Belongs here:** it is true for every client, so it belongs in the category profile (E1).
5. **The reason:** vague, wrong for one of its protections, does not justify the raise, or not plain (E6).
6. **No repeats:** another entry gives the same reason for the same protection (E7).

A **minor** finding is everything else that could read better. It is a note and never fails the item.

## Worked examples (decided by the person)

- **Shadow AI raises DE.CM-01, 03, 06 and 09 to `irreversible`:** data pasted into unapproved AI cannot be recalled, so
  the harm itself reaches further (E3).
- **Shadow AI only explains ID.AM-02, ID.AM-03, PR.AT-01 and GOVERN 1.6:** unapproved tools are services nobody listed,
  but a gap there leads to harm the same way as before (E3).
- **Agents and MCP raise GV.SC-06, GV.SC-07 and GOVERN 6.1 to `with_another`:** a third-party MCP server is a supplier
  nobody checked, connected straight to the client's systems (E3, E5).
- **Agents only explain PR.AA and PR.DS rows:** these are already harm by itself and irreversible (E3, E5).
- **Model hosting raises PR.PS-01 to `by_itself` and `irreversible`:** an open model endpoint or store of model files
  gives the IP away with no other control failing (E3).
- **`ai_holds_ip` includes `hosting`:** the host holds the model and the data it serves. It covers PR.PS-01 too
  (E1, E4).
- **A RAG index or knowledge graph is IP because of the client's data.** That is all it shares with a model, so both are
  in `ai_holds_ip`. Keeping one in your own cloud is not hosting a model: `model_hosting` holds only for a client that
  hosts a model (E1).
- **PR.DS-01 is in four entries and that is right:** an agent can send data out; RAG can show documents the person
  asking may not open; a stolen copy of the IP cannot be recalled; a vendor holds the data (E7).
- **No entry for code generation:** secure development and monitoring already cover it (E1).
- **No entry for a model given to others:** harm to customers comes in through the people answer and the AI usage sheet
  (E1).
- **`regulated` only explains PR.AA-02:** deepfakes can defeat identity checks by sight or voice (E3).
