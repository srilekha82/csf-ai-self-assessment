# csf-ai-self-assessment wiki

Covers: `TODO.md` (stages and status), `.claude/commands/` (what you can run)

For technical people who run the tool, maintain its question banks, or change it. New here: start with
[Getting started](Getting-started.md).

## What it is
A self-assessment for cybersecurity and AI. A short intake about an organisation produces one questionnaire
(`questionnaire_<org>.xlsx`) with three question sheets: **NIST CSF 2.0**, **NIST AI RMF 1.0** (scoped by how the
organisation uses AI) and **External AI** (what AI outside the organisation changes; every organisation gets it). It is
a self-check, not an official assessment.

Questions are never written during a client run. They are prepared once, checked, and stored in **question banks**;
each run only picks from them by fixed rules.

## Stages and status
| Stage | What | Status |
|---|---|---|
| Bank building | CSF banks from CISA's CSET; AI RMF and External AI banks written by agents, checked by a second agent, reviewed by a person | Built; rebuilt when a source changes or a bank passes its age limit |
| 1. Questionnaire | Intake → one workbook for the control owners | Done |
| 2. Answers → profiles | The answered workbook → a CSF and an AI RMF profile spreadsheet with maturity and priority | Done |
| 3. Reports | A summary page and one report per profile: heatmap and phased roadmap | Done |

The plan and what is left: [`TODO.md`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/TODO.md).

## I want to…
In Claude Code, `/how-to` lists every command, and `/how-to <question>` answers from this table and the one page it
points to.

| I want to… | Page |
|---|---|
| Run a client from intake to reports, step by step | [Running a client end to end](Running-a-client.md) |
| Set up and make my first questionnaire | [Getting started](Getting-started.md) |
| Make a questionnaire for a client, or redo one sheet | [Making a questionnaire](Making-a-questionnaire.md) |
| Know what is in the workbook: sheets, columns, intake questions | [The questionnaire](The-questionnaire.md) |
| Prefill a client's workbook from its SoA, or know which SoA files are read | [Prefilling the questionnaire](Prefilling.md) |
| Let a small model on this computer read any SoA and the typed answers, or choose which model | [The local model](Local-model.md) |
| Give the tool to someone as a zip, without git or Claude | [The package](Package.md) |
| Check the filled workbook and list what each team still has to answer | [Checking the answers](Checking-the-answers.md) |
| Score the answers into the CSF and AI RMF profiles: levels, priority, targets | [Scoring](Scoring.md) |
| Make the reports: summary page, heatmap, roadmap | [Reports](Reports.md) |
| Build or change the roadmap's dependency tree (what comes first) | [Roadmap dependencies](Roadmap-dependencies.md) |
| Understand how the parts fit and the principles behind them | [Architecture](Architecture.md) |
| Know where the CSF questions come from and what certifications change | [CSF track](CSF-track.md) |
| Understand AI areas, the mapping and the AI RMF banks | [AI RMF model](AI-RMF-model.md) |
| Know what External AI is and why it covers what it covers | [External AI](External-AI.md) |
| Rebuild the CSF banks | [Building the CSF banks](Building-the-CSF-banks.md) |
| Map the AI areas, rebuild the AI RMF or External AI banks | [Building the AI banks](Building-the-AI-banks.md) |
| Review or edit the mapping, questions or threats in Excel | [Review sheets](Review-sheets.md) |
| Draft or redraft the AI RMF rows with agents, review what fails, or add a harness | [Harnesses](Harnesses.md) |
| Measure an evaluator (a changed prompt, a new model) on its eval set | [Harnesses](Harnesses.md#eval-sets) |
| Run a harness or an exam with another model (a provider, a gateway, Ollama) | [Harnesses](Harnesses.md#with-any-model) |
| Change a rule, a limit, a menu, a wording or a prompt | [Making changes](Making-changes.md) |
| Change what the prefill puts on which row | [Making changes](Making-changes.md#changing-the-prefill) |
| Find a file, or know what a run folder holds | [Where things live](Where-things-live.md) |
| See what happened in a run or build, and who decided | [Audit and traceability](Audit-and-traceability.md) |
| Check whether the wiki still matches the code | [Making changes](Making-changes.md#keeping-the-wiki-in-step) |
| Know what a term means | [Glossary](Glossary.md) |
