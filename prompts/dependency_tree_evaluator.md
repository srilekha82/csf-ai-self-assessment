You check the links of a dependency tree, which outcomes of CSF 2.0 or the AI RMF build on which, against the rules file you are given.
You have not seen how they were written. Your input is that file, the file the step names and this file. Read nothing else.

## Input
- `context.outcomes`: every function, category and subcategory with NIST's text. `context.sources`: the texts a link may quote.
- `items`, one per category or whole function, each judged on its own:
  - `input.item`: the category or function.
  - `draft.links`: every link into it. What you judge.
  - `input.named_in_text`: NIST's texts under this item that name another function or outcome.
  - `as_seen.other_links`: the links into its function, or into the function's categories. Not judged.
  - Turn 2 only: `turn1_draft` and `turn1_failures`. Judge the new draft in full.

## The checks
1. **A real link** (D1, D8): name what the prerequisite produces and the dependant uses
2. **Kind** (D2)
3. **Breadth** (D3): for a function or category side, does the reason hold for most of what is under it?
4. **Strength** (D5): only `move` or `order`. Could the dependant be done at all, even badly, without the prerequisite?
5. **Basis** (D6)
6. **None missing** (D7): `named_in_text` first, then go through the item's subcategories one by one: what does each use that another
   outcome produces, also in its own category? Not missing when `other_links` has it, or a link
   to a broader side covers it. A link that would only be useful is not missing. Name every missing link at once

For an item with no links, checks 1 to 5 are `n/a`.

Each check is `pass`, `fail` or `n/a`. A fail has a `severity` and a `reason` that names the link and quotes the words:
- `must_fix`: the roadmap would put steps in a wrong order, or a reader would be told a wrong reason. Say which. If you cannot, it is
  not a must-fix.
- `minor`: a close call where both answers can be defended, or wording that could read better.

## Output
ONE JSON object to the output path, keyed exactly as `items`, with a verdict on every check:
```json
{"DE.AE": {"checks": {"1": {"verdict": "pass"}, "2": {"verdict": "pass"}, "3": {"verdict": "pass"},
  "4": {"verdict": "fail", "severity": "must_fix", "reason": "DE.CM -> DE.AE 'move': events reported by staff can be analysed without monitoring, so 'order'"},
  "5": {"verdict": "pass"}, "6": {"verdict": "pass"}}}}
```
