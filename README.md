# csf-ai-self-assessment

<!-- OUTLINE (docs refactor): sections final, text to fill. Today's README text is kept below each heading where it
still fits. -->

## What it does
_To fill (3-4 lines):_ a self-assessment for cybersecurity and AI. From a short intake about your organisation it builds
one questionnaire (`questionnaire_<org>.xlsx`): NIST CSF 2.0, NIST AI RMF 1.0, and External AI (what AI outside your
organisation changes). Not an official assessment: a self-check of where you stand.

```
Stage 1: questionnaire  →  Stage 2: answers → maturity scores  →  Stage 3: reports
(done)                     (next)                                  (later)
```

## Use it
_To fill:_ open a GitHub Codespace (sets everything up), or `python3 -m venv .venv && .venv/bin/pip install -r
requirements.txt`; then in Claude Code, `/generate-questions`. The file lands in `runs/<Org>_<date>/`; send it to the
people who own the controls. `/how-to` lists everything else you can do.

## Keep private
_To fill:_ `runs/` holds your organisation's answers and is never committed. CIS text is never committed (licence).

## More
- **[Wiki](https://github.com/srilekha82/csf-ai-self-assessment/wiki):** how it works, how to run and maintain it,
  how to change it.
- **[Issues](https://github.com/srilekha82/csf-ai-self-assessment/issues):** bugs, questions, ideas.

## Sources
_To fill:_ NIST (CSF 2.0, AI RMF 1.0 Playbook), CISA (CSET questions), CIS (safeguard ids only; CC BY-NC-ND 4.0).
