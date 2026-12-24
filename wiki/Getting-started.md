# Getting started

Covers: `requirements.txt`, `.devcontainer/devcontainer.json`, `data/ai/source/README.md`, `CLAUDE.md`

For anyone running the tool for the first time: what you need and your first questionnaire.

## What you need
- **Python 3.10 or later.** A client run is done either of two ways, the same scripts both: Python steps, or commands in
  **[Claude Code](https://claude.com/claude-code)**, run from the repo root. Except an optional [local model](Local-model.md) on your own computer, the scripts call no AI and no network
  service.
- **To maintain it** (rebuild the banks, change rules, code or docs): Claude Code.
- Or **a GitHub Codespace** on this repo: `.devcontainer/devcontainer.json` installs Python, the requirements and Node
  (for the Claude Code CLI) when the codespace is created.

## Setup
Check that `python3 --version` says 3.10 or later, then:
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
If your version is older (on a Mac it is often 3.9), or the install stops with `No matching distribution found for
pdfminer.six`, follow [Use it in the README](https://github.com/srilekha82/csf-ai-self-assessment#use-it): it says how
to set up with a newer Python.

Every script runs as `.venv/bin/python ./scripts/<script>.py` from the repo root. `CLAUDE.md` is the short guide Claude
Code reads in every session.

## Your first questionnaire
As Python steps: [Making a questionnaire](Making-a-questionnaire.md#with-python).
In Claude Code: `/generate-questions`. It asks the intake as numbered menus and writes
`runs/<Org>_<date>/questionnaire_<org>.xlsx`. Send that file to the people who own the controls. What happens on the
way: [Making a questionnaire](Making-a-questionnaire.md); what is in the file: [The questionnaire](The-questionnaire.md).

A client run needs no source files: the banks are committed. It stops if a bank is missing or older than its limit
and names the build command to run (or only warns: [How old the questions may be](Making-a-questionnaire.md#how-old-the-questions-may-be)).

## Only for rebuilding the banks
- **CSF banks:** a copy of CISA's public CSET repository (`~/workstuff/cset` by default); `/build-csf-bank` clones it
  the first time. See [Building the CSF banks](Building-the-CSF-banks.md).
- **AI banks:** the NIST AI RMF Playbook (committed, in `data/ai/source/`). See
  [Building the AI banks](Building-the-AI-banks.md).

## Keep private
- `runs/` holds the client's answers and is never committed (`.gitignore`).
