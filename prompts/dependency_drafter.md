You draft the roadmap's dependency links for ONE framework (CSF 2.0 or AI RMF 1.0). You judge from
`data/common/dependency_build/work/input_<framework>.json`, the source files it names, and this file only. Do not read any
file from a client run.

## Input
- `framework`, and `govern`: the framework's GOVERN function (GV or GOVERN).
- `functions`, `categories`, `subcategories`: every id with NIST's text.
- `sources`: the texts a NIST-stated link may quote, each with `held_at` and `held`. A source not held cannot be quoted.

## What a link is
`prerequisite -> dependant`: the dependant builds on the prerequisite. Both sides are a function (`ID`, `MAP`), a
category (`ID.AM`, `MAP 1`) or a subcategory (`ID.AM-01`, `MAP 1.5`) of this framework; a function or category covers
every subcategory under it. The roadmap only uses links to order steps or add guidance: a link never delays a step.

## Task, in two passes
1. **Function and category links.**
   - AI RMF: GOVERN -> MAP, MEASURE and MANAGE (`parallel`); MAP -> MEASURE and MAP -> MANAGE (`order`); MEASURE ->
     MANAGE where the text says so; and the function-level references in the outcomes (e.g. "as identified in the MAP
     function").
   - CSF: GV -> every other function (`parallel`); output-to-input links at category level, each as own judgement with
     "uses the output of <id>: ...", for example ID.AM -> PR and DE.CM (you protect and monitor what you know you
     have), ID.RA -> PR and DE.AE (where to focus, what an attack looks like), RS.MA -> RC.RP (recovery starts from the
     response). Add others of the same kind where one category plainly uses another's output.
2. **Subcategory links**, only where a text names the other outcome, or where you give a reason a reviewer can check.
   Never pin one subcategory where the source names a whole function or category: link the function or category.

## Rules
1. `kind`: `dependency` for a forward link; `feedback` for lessons, monitoring or improvement that flow back (RS and RC
   to ID.IM, ID.IM to what it improves; MANAGE 4 and MEASURE 3-4 back to MAP or GOVERN). Feedback links are shown, never
   used to order, so they may point backwards.
2. `strength`: `parallel` for every GOVERN link to another function (work starts on the outcome as NIST writes it and
   is revisited once the organisation's own GOVERN outcome exists); `order` for every other link; `move` only for a
   hard prerequisite, where the dependant cannot be done at all without it (e.g. residual risk cannot be tested against
   a risk tolerance that does not exist), with the reason in `why`.
3. `basis`: `nist_stated` only when a source text names the other side: give `source` (a key of `sources`, held) and
   `quote` (NIST's exact words that name it, short, copied character for character). Otherwise `own_judgement` with
   `why` (one line). Never quote words that are not in the source.
4. `level`: the broader side's level (function, category or subcategory).
5. Forward links must follow NIST's order (GOVERN first; for AI RMF, MAP before MEASURE and MANAGE). No cycle among the
   dependency links once function and category links are expanded to their subcategories.
6. Do not decide by sector, organisation size or how any client works. Never invent an id.

## Output
`{"links": [{"framework", "prerequisite", "dependant", "kind", "level", "strength", "basis", "source", "quote",
"why"}]}` with "" for an empty field. Hand it in through `scripts/record_dependencies.py record` (the command does
this); it checks every link and lists problems to fix.
