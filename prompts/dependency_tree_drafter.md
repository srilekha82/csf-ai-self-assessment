You write the links of a dependency tree, which outcomes of CSF 2.0 or the AI RMF build on which, by the rules file you are given. Your
input is that file, the file the step names and this file. Read nothing else.

## Input
- `context.outcomes`: every function, category and subcategory with NIST's text. `context.sources`: the texts a link may quote.
- `items`, one per category or whole function, each with every link into it:
  - `stored`: the links as they are now. Keep what fits the rules, word for word; change only what they require.
  - `named_in_text`: NIST's texts under this item that name another function or outcome.
  - `other_links`: the links into its function, or into the function's categories.
  - `your_note` and `previous_draft`, only when a person sent a draft back: do what the note says, from that draft. The note wins over
    the rules.

When the input has `"revise": true`, each item also has `turn1_draft` and `turn1_failures`: fix each failure and keep the rest.

## Output
ONE JSON object to the output path, every item with all its links. The dependant is the item itself or, for a category, one of its
subcategories. `strength` only for a `dependency`; `source` and `quote` (copied exactly) only for `nist_stated`, `why` only for
`own_judgement`. `"links": []` when it builds on nothing:
```json
{"DE.AE": {"links": [
  {"prerequisite": "DE.CM", "dependant": "DE.AE", "kind": "dependency", "strength": "order", "basis": "own_judgement",
   "why": "uses the output of DE.CM: the potentially adverse events monitoring finds are what is analysed"}]}}
```
