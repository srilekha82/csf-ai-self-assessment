# Review checklist for csf-ai-self-assessment

When reviewing a pull request, check each change against these rules (the full text is `DESIGN_RULES.md`). Name the
rule and the file and line for each breach. Report only real breaches; do not restate the rules.

1. **A client run is scripts only.** Intake, questionnaire, prefill, merge, check, scoring and reports call no AI and
   no network service, and print counts and paths, never the client's answers. The one exception: the packaged local model, started and
   asked only by `scripts/local_model.py`, to read an SoA's listed attributes and to check the filled answers
   (`reading_rules.json`). It never sets a level; any other use of a model in a client run is a breach.
2. **Scripts never decide.** They parse, look up, validate, format and write. Judgement goes to an agent: a prepare
   script writes its input, the agent hands in a file, a record script validates and stores it.
3. **One door for agent output.** Agent output is stored only through a record script that uses
   `audit.record_agent_output` (it keeps the latest judgement record). Never stored by hand or inline.
4. **Everything is audited.** Every script calls `audit.begin`, then `finish` or `fail`, refusals included. No other
   logging scheme.
5. **Rules and text live in data files, not code.** Limits, rules, menus, wordings and column names belong in
   `data/**/*.json` or `templates/`. A literal rule, label or wording in a script is a breach.
6. **Paths come from `scripts/config.py`** (`RUN_FILES` and `run_file()` for a run folder). A script that types its
   own file name or path is a breach.
7. **Each fact in one place.** No second copy of a list, constant, wording or helper; import the shared one. NIST's
   outcome text lives in `data/csf/csf2_core.json` and `data/ai/ai_rmf_core.json`; the profile templates' copy is the
   one allowed exception, guarded by `tests/check_data.py`.
8. **Rules files carry no dates or history.** A data file's `description` says what it holds, not who decided what
   when. History belongs in git.
9. **Never commit client data or unshareable text.** Nothing under `runs/`; no text from a source whose licence does
   not allow sharing it (the sources used are NIST's and CSET's).
10. **The wiki stays in step.** A changed script, command, prompt, template or policy data file updates the wiki page
    whose `Covers:` line names it, in the same PR; a new file is added to a page's `Covers:` line.
11. **Tests use frozen copies.** Unit tests read their rules from `tests/fixtures/` (one frozen copy per rule file),
    never the real `data/` files, and write only to a temp dir.
12. **Commands are thin.** A command file holds only its steps; the why lives in a script header or the wiki.
13. **One harness process.** A new agent harness is a file in `data/harnesses/`, a module with the hooks, two
    prompts and an eval set, run by `scripts/harness.py`; copying its steps (prepare, assemble, record, review) into
    new code or a new command is a breach. Eval sets (`data/evals/`) hold generic content only.
