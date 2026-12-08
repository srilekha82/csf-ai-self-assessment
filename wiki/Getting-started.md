# Getting started

Covers: `requirements.txt`, `.devcontainer/devcontainer.json`, `data/ai/source/README.md`, `CLAUDE.md`

For anyone running the tool for the first time: what you need and your first questionnaire.

## What you need
- **Python 3.** A client run is done either of two ways, the same scripts both: Python steps, or commands in
  **[Claude Code](https://claude.com/claude-code)**, run from the repo root. The scripts call no AI and no network
  service.
- **To maintain it** (rebuild the banks, change rules, code or docs): Claude Code.
- Or **a GitHub Codespace** on this repo: `.devcontainer/devcontainer.json` installs Python, the requirements and Node
  (for the Claude Code CLI) when the codespace is created.

## Setup
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
Every script runs as `.venv/bin/python ./scripts/<script>.py` from the repo root. `CLAUDE.md` is the short guide Claude
Code reads in every session.

## Your first questionnaire
As Python steps: [Making a questionnaire](Making-a-questionnaire.md#with-python).
In Claude Code: `/generate-questions`. It asks the intake as numbered menus and writes
`runs/<Org>_<date>/questionnaire_<org>.xlsx`. Send that file to the people who own the controls. What happens on the
way: [Making a questionnaire](Making-a-questionnaire.md); what is in the file: [The questionnaire](The-questionnaire.md).

A client run needs no source files: the banks are committed. It stops if a bank is missing or older than its limit
and names the build command to run.

## Only for rebuilding the banks
- **CSF banks:** a copy of CISA's public CSET repository (`~/workstuff/cset` by default); `/build-csf-bank` clones it
  the first time. See [Building the CSF banks](Building-the-CSF-banks.md).
- **AI banks:** the NIST AI RMF Playbook (committed) and the three CIS Controls v8.1 AI companion guides, which you
  download yourself into `data/ai/source/` (`data/ai/source/README.md` says which). See
  [Building the AI banks](Building-the-AI-banks.md).

## Keep private
- `runs/` holds the client's answers and is never committed (`.gitignore`).
- CIS text is never committed: the CIS guide PDFs and the text parsed from them stay on your machine (CC BY-NC-ND
  4.0). The repo keeps only the safeguard ids.
