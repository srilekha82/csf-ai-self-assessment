# /dependencies

Has links of the roadmap's dependency tree drafted and checked by their harness, for you to review (rarely redone). Argument: the
items, a category (`GV.OV`, `MAP 3`) or a whole function (`PR`), or none. How it works: `wiki/Roadmap-dependencies.md` (read only if
the user asks).

Tools: Bash, Read, Agent. Working directory: repo root. Say little: the script summary lines and the final report.

1. Follow `/harness dependency_tree` with `--ids` and the items the user names; with none named, `--missing` (the items whose stored
   links break a check). `--all` (51 items) only if the user asks. Every change waits for the user in
   `data/common/authoring/review_dependency_tree.xlsx`. The evaluator only advises (its exam has not passed): give its findings as
   advice, never as a decision.
2. When their decisions are imported and the data checks pass, say that the next `/report` of every client uses the changed tree.
