# csf-ai-self-assessment

A self-assessment for cybersecurity and AI. From a short intake about your organisation, it builds one questionnaire
(`questionnaire_<org>.xlsx`) with three sheets: **NIST CSF 2.0**, **NIST AI RMF 1.0** (tailored to how you use AI),
and **External AI** (what AI outside your organisation changes for your security and your business). It is a
self-check of where you stand and what to be aware of, not an official assessment.

```
Stage 1: questionnaire  →  Stage 2: answers → maturity profiles  →  Stage 3: reports
(done)                     (next)                                    (later)
```

## Use it

You need Python 3 only. Running it for your organisation uses no AI and sends nothing anywhere: your intake,
questionnaire and answers stay on your machine. [Claude Code](https://claude.com/claude-code) is used to maintain it
(question banks, rules, code), and is optional for running it.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Then either run the Python steps in the wiki ([Making a questionnaire, Without
Claude](https://github.com/srilekha82/csf-ai-self-assessment/wiki/Making-a-questionnaire#without-claude)), or, in
Claude Code from the repo root, `/generate-questions`. Both ask the intake as numbered choices and write
`runs/<Org>_<date>/questionnaire_<org>.xlsx`. Send that to the people who own the controls. A GitHub Codespace on this
repo sets everything up.

## Keep private

`runs/` holds your organisation's answers and is never committed. CIS text is never committed either (its licence does
not allow it); the repo keeps only CIS safeguard ids.

## More

- **[Wiki](https://github.com/srilekha82/csf-ai-self-assessment/wiki):** how it works, how to run and maintain it,
  and how to change it.
- **[Issues](https://github.com/srilekha82/csf-ai-self-assessment/issues):** bugs, questions and ideas.

## Sources

Free, public material from:
- **NIST:** the Cybersecurity Framework (CSF) 2.0 and the AI Risk Management Framework (AI RMF) 1.0 Playbook.
- **CISA:** the cybersecurity questions, from its free assessment tool [CSET](https://github.com/cisagov/cset).
- **CIS (Center for Internet Security):** the ids of its safeguards only; CIS's text is not included (CC BY-NC-ND 4.0).
