# csf-ai-self-assessment

A self-assessment for cybersecurity and AI. From a short intake about your organisation, it builds one questionnaire
(`questionnaire_<org>.xlsx`) with three sheets: **NIST CSF 2.0**, **NIST AI RMF 1.0** (tailored to how you use AI),
and **External AI** (what AI outside your organisation changes for your security and your business). It is a
self-check of where you stand and what to be aware of, not an official assessment.

```
Stage 1: questionnaire  →  Stage 2: answers → maturity profiles  →  Stage 3: reports
(done)                     (done)                                    (done)
```

## Use it

You need Python 3.10 or later. There are two ways to run it, the same scripts both: Python steps, or commands in
[Claude Code](https://claude.com/claude-code). The scripts call no AI and no network service,
except an optional small language model that runs on your own computer ([The local model](wiki/Local-model.md)); none is set
yet.

Check your version first, as `python3` can be older (on a Mac it is often 3.9):

```bash
python3 --version
```

If it is 3.10 or later, set up the environment:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

If it is older, install a newer one (from [python.org](https://www.python.org/downloads/), or `brew install python@3.13`
on a Mac) and name it in the command, here for 3.13:

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

If the install stops with `No matching distribution found for pdfminer.six`, `.venv` was made with a Python older than
3.10: delete it (`rm -rf .venv`) and run the command for a newer Python.

Then run the Python steps in the wiki ([Making a questionnaire, With
Python](https://github.com/srilekha82/csf-ai-self-assessment/wiki/Making-a-questionnaire#with-python)), or, in
Claude Code from the repo root, `/generate-questions`. Both ask the intake as numbered choices and write
`runs/<Org>_<date>/questionnaire_<org>.xlsx`. Before you send it, prefill it from your ISO 27001 SoA, if you have one:
`/prefill runs/<Org>_<date>`, or the Python steps in `.venv/bin/python ./scripts/prefill.py --help`. Then send it to
the people who own the controls. When it comes back (copies teams filled combined into one workbook by hand),
`/score runs/<Org>_<date>` checks the answers (listing per team what is still missing, if anything), and scores them into the two
self-rated profiles (CSF 2.0 and AI RMF) for you to review and accept; then
`/report runs/<Org>_<date>` turns them into a summary page and one report per framework, with a heatmap and a phased
roadmap. A GitHub Codespace on this repo sets everything up.

## Keep private

`runs/` holds your organisation's answers and is never committed.

## More

- **[Website](https://srilekha82.github.io/csf-ai-self-assessment/):** why security and AI belong together, how the tool
  works, and an example report, for non-technical readers.
- **[Wiki](https://github.com/srilekha82/csf-ai-self-assessment/wiki):** how it works, how to run and maintain it,
  and how to change it.
- **[Issues](https://github.com/srilekha82/csf-ai-self-assessment/issues):** bugs, questions and ideas.

## Licence

[Apache License 2.0](LICENSE): you may use, change and share it, also commercially, if you keep the licence and notices.
The material from the sources below stays under its own terms.

## Sources

Free, public material from:
- **NIST:** the Cybersecurity Framework (CSF) 2.0 and the AI Risk Management Framework (AI RMF) 1.0 Playbook.
- **CISA:** the cybersecurity questions, from its free assessment tool [CSET](https://github.com/cisagov/cset)
  (Cyber Security Evaluation Tool), developed by CISA with Idaho National Laboratory and released under the MIT and
  Apache 2.0 licences. The question sets used (ACET, CPG2, SSG IT and CSF 2.0) are US government content.
