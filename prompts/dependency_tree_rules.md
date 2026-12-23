# Dependency tree rules

A link, `prerequisite -> dependant`, says that one outcome builds on another in the same framework. A side is a function, category or
subcategory, and covers every subcategory under it. *(script)*: already checked by a script, do not judge it.

**D1. A real link.** The dependant uses something the prerequisite produces: an inventory, a plan, a tolerance, a finding. The same
topic, or "good to have first", is not a link.

**D2. Kind.** `dependency`: the dependant needs it to do its work. `feedback`: lessons, monitoring or improvements flow back and
change something that already exists.

**D3. As broad as it is true.** Link a function or category when NIST names it or the reason holds for most of it; otherwise only the
subcategories it holds for.

**D4. Not said twice.** Inside a broader link, a narrower one stays only as a `move`, or as an `order` link from a narrower
prerequisite *(script)*.

**D5. Strength,** for a `dependency` only:
- `parallel`: from GV or GOVERN to another function, always *(script)*.
- `move`: the dependant cannot be done at all without it. Between two subcategories only *(script)*.
- `order`: every other link.

**D6. Basis.** `nist_stated`: the `quote` names the other side by its id or its function's or category's name. Everything else is
`own_judgement`: `why` says what the prerequisite produces and what the dependant does with it.

**D7. None missing:** a text that names another outcome, or an outcome that plainly uses another's result.

**D8. The same for every organisation.**

## Hard cases
- `move`: ID.IM-04 to RS.MA-01 and RC.RP-01: a plan cannot be carried out before it exists.
- GV.RM to GV.OV is a `dependency` (there must be a strategy to review); GV.OV to GV.RM is `feedback` (the review changes it).
