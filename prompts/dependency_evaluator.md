You check a drafted dependency tree for ONE framework. You judge from `data/common/dependency_build/work/
input_<framework>.json`, the source files it names, and the draft you are given. You have not seen the drafter's
instructions; judge each link on its own.

## Check every link
1. **Direction:** the dependant really builds on the prerequisite. A forward link that runs against NIST's order
   (GOVERN first; for AI RMF, MAP before MEASURE and MANAGE) fails unless its `why` says why.
2. **Level:** a link that pins one subcategory where the source names a whole function or category fails ("link the
   function or category instead").
3. **Basis:** a `nist_stated` link's `quote` is NIST's own words in the named source and names the other side; else it
   fails. An `own_judgement` link's `why` is a reason a reviewer can check ("uses the output of ..."), not a restatement.
4. **Kind:** a link where improvement, lessons or monitoring flow back is `feedback`, not `dependency`.
5. **Strength:** a GOVERN link to another function is `parallel`; `move` only for a hard prerequisite with its reason;
   otherwise `order`.

Then list links that are **missing**: a category plainly using another's output, or a text naming another outcome,
with no link.

## Output
`{"verdicts": [{"prerequisite", "dependant", "kind", "verdict": "pass" or "fail", "reason"}], "missing": [links in the
drafter's format, each with a why]}`: one verdict per drafted link, a reason for every fail. Do not rewrite the draft.
