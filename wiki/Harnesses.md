# Harnesses

Covers: `scripts/harness.py`, `scripts/harness_driver.py`, `data/harness_models.json`, `requirements-maintain.txt`, `scripts/rows_harness.py`, `scripts/profiles_harness.py`,
`scripts/exposure_harness.py`, `scripts/mapping_harness.py`, `scripts/questions_harness.py`,
`scripts/external_harness.py`, `scripts/dependency_harness.py`, `data/harnesses/`, `.claude/commands/harness.md`,
`.claude/commands/harness-eval.md`, `prompts/questionnaire_rows_*.md`,
`prompts/category_profiles_*.md`, `prompts/exposure_rules_*.md`,
`prompts/ai_rmf_mapping_*.md`, `prompts/ai_rmf_questions_*.md`,
`prompts/external_ai_questions_*.md`, `prompts/question_writing_rules.md`, `data/evals/`

For the maintainer: the one process every agent harness follows, and the eval sets that measure the agents. A
**harness** is an agent that drafts an item (a row, a question, a profile), a second agent that checks it, and a
person who decides what still fails. Today the questionnaire rows, the category profiles, the exposure
rules, the AI RMF mapping, the AI RMF questions, the External AI questions and the roadmap's dependency tree run on it.

## When a harness is needed
Use a harness when **all** of these hold:
- **It needs judgement.** Writing or deciding content that no fixed rule can produce: a question, a row's bullets, a
  mapping row, a dependency link, a category's profile. If a script can decide it (parse, look up, count, compare),
  it is a script, not a harness.
- **It is generic content, made at maintenance time and reused for every client:** banks, rows, rules and profiles.
  A client run never uses a harness: what seems to need judgement there is turned into rules built here, or left to
  a person.
- **There are enough items that a second check pays off,** and they will be redone (a source or rule changes, a bank
  is rebuilt), so the same steps and the eval set are worth keeping.

No harness when:
- **A person decides it directly** and the spreadsheet or file is the decision: the AI areas (`ai_areas.xlsx`), the
  External AI threats and impacts, the list of External AI subcategories. An agent may suggest; the person decides.
- **It is a small, one-off edit** to a data file (a wording, a limit, one exception): the maintainer makes it, and the
  data checks guard it.
- **The content is copied, not written:** the CSF questions are CSET's own, word for word, built by scripts.

Before adding one, ask: what would the evaluator's checks be, and could I plant a mistake for each? If you cannot
name the checks, the task is not yet clear enough for a harness.

## The process
```mermaid
flowchart LR
    ST["harness.py start"]:::script --> D["drafter<br/><small>in parts</small>"]:::agent
    D --> C1{"script's checks"}:::script
    C1 -- problems --> D
    C1 --> E["evaluator<br/><small>fresh context</small>"]:::agent
    E --> C2{"a verdict on<br/>every check?"}:::script
    C2 -- no --> E
    C2 -- "fails" --> D2["drafter revises<br/><small>turn 2, failed items only</small>"]:::agent
    D2 --> E2["evaluator"]:::agent
    C2 -- "all pass" --> R["record"]:::script
    E2 --> R
    R --> S([store: decided_by agent]):::file
    R --> RV([review sheet]):::file
    RV --> P["you: pass, redraft, keep_old"]:::you
    P --> S2([store: decided_by human]):::file
    P -- "redraft + note" --> ST
    P --> EV([eval set]):::file

    classDef script fill:#dbeafe,stroke:#2563eb,color:#111
    classDef agent fill:#ffedd5,stroke:#ea580c,color:#111
    classDef you fill:#dcfce7,stroke:#16a34a,color:#111
    classDef file fill:#f9fafb,stroke:#9ca3af,color:#111
```

- **The steps live in a script.** `harness.py next <h> --tag <t>` does every script step itself and prints the agent
  steps still to do as JSON (`{"step": "agents", "tasks": [...]}`): the prompt, the input file, where to write. Each
  task is a fresh agent with only its prompt and its input. `/harness` follows it with Claude subagents,
  `harness_driver.py` by calling the models you name ([With any model](#with-any-model)).
- **Parts.** An agent is given `batch_size` items at a time (compact JSON); the parts of a step run side by side and
  the script merges them.
- **One rules file for both agents.** A harness may name a rules file (`prompts.rules`): both agents get it with their
  input, so the drafter writes by the same rules the evaluator checks against, and the two prompts cannot drift
  apart. Each prompt then holds only its own job (the drafter: the format; the evaluator: the verdicts). `prompts.rules` may
  name several files: rules that harnesses share live once, in `prompts/question_writing_rules.md` (questions), and the
  harness's own file holds only what is special to it. Agents read every file on every run, so a rules file holds only what
  they need; explanations for the maintainer go here and in the harness's `description`.
- **Two turns.** The evaluator gives a verdict (pass, fail, n/a) on every check of every item, with a reason on every
  fail. The drafter revises only the failed items once; the evaluator judges the revision. An item passes when its
  last verdict has no must-fix fail.
- **Must fix, or minor.** Every fail has a `severity`. **must_fix** (it breaks a rule so that a reader gets something wrong: the reason quotes
  the words and says what a reader would get wrong) fails the item. **minor** (it could read better; the reader still
  gets it right) is a note: kept in the judgement record and shown, marked "minor", beside the reasons of an item that
  waits for review. It never fails an item. A fail with no severity counts as must-fix, so a harness whose prompt
  does not ask for one works as before.
- **The script decides what it can; the agent judges meaning.** What a fixed rule can decide (counts, ids, word limits,
  the same text twice) is in the module's `validate`, never in the evaluator's checks: it gives the same answer every
  time, with any model, at no token cost. What a script can only suspect it passes to the evaluator as
  `script_hints` (the module's `hints`), to judge; a hint never fails an item by itself.
- **The script checks first.** What a script can check (the module's `validate`) is checked before the evaluator sees
  a draft; a part with problems goes back to its agent, at most `max_fix_attempts` times, then the run stops.
- **One door.** The run is recorded through `audit.record_agent_output` (the latest record of each harness, in the
  build folder's `judgement_log/`: the models, the prompts' hashes, what was handed in). Passing items are stored, `decided_by`
  agent. An item a person decided is never overwritten unless the run is started with `--replace-human`, which the
  person must agree to.
- **Then the data checks.** When anything was stored, `next`'s `done` carries `then`: the harness's `after_store`
  commands (for the rows: the data checks, including `tests/check_picks.py`, which pins each typical client's rows,
  row kinds and the limit of 100 required items). `/harness` runs them and shows any failure; it never fixes one inline.
- **Always review** (`always_review` in a harness's file): the agents never store anything. A draft that passes waits
  for you too, and the evaluator's verdict is advice; one that passes and changes nothing is dropped. Only your pass
  replaces what is stored, so a run needs no `--replace-human`. For items that set priorities (category profiles,
  exposure rules).
- **What still fails waits for you** in `review/<harness>.json` and the review sheet. It is never stored before you
  decide.

## The review sheet
The same for every harness: one line per item waiting for you.

| Item | Draft | Stored now | Status | Evaluator's reason | Decided by | Your decision | Your note |
|---|---|---|---|---|---|---|---|

Draft and Stored now are read-only text (the module's `show`): you do not edit the draft. The reason column also says
what the script sees the draft would change (the module's `flags`, never shown to the evaluator). Your decision:
- **pass**: stored as decided by you; no agent overwrites it.
- **redraft**: your note is the drafter's instruction; `/harness <h>` with `--redraft` redrafts it and the evaluator
  checks it again.
- **keep_old**: the draft is dropped; what is stored stays.

`harness.py review import <h>` reads your decisions (it refuses a redraft without a note) and records them, as a
person's, in the judgement log. Each decision also joins the eval set.

## Eval sets
`data/evals/<harness>/cases.json`: items the evaluator is asked to judge, each with the verdict expected. Generic
content only (rows, questions, profiles), never client data; a data check refuses anything from a run.

| Source | What | Expected |
|---|---|---|
| accepted | an item as accepted, chosen so that between them they are every kind of item (the module's `covers`) | pass |
| planted | an accepted item with one mistake put in (`planted` in its file: words about building AI for users, a bullet asked again in other words, two asks bundled in one bullet, a bullet that also asks who owns it and where it is recorded, bullets naming each other's bank questions, a bullet cut short after a word that needs more ("set by"), a made-up term, a Show line that is a practice, a Show line a user reads asking for evidence of training models, a word ("them") that points to nothing, theme titles swapped so neither fits its bullets, a bank question dropped for no reason, another function's verb, a core question that leans on its bullets) | fail, on the named checks |
| human | your decision in the review sheet | pass, or fail for redraft and keep_old |

**The gold is what a person decided.** Every stored item says who decided it (`decided_by`: human, or agent when it
was stored because it passed the evaluator; a data check fails an item without it). Accepted cases and the items
planted mistakes are put into come only from items a person decided: an item an agent stored joins once you pass it
in the review sheet. Otherwise the evaluator would be graded on its own approvals.

**Coverage, not size.** Every eval run costs tokens, so the set is chosen to cover the rules and the variety of the
data, not to hold every item: a few planted cases per kind of mistake (one kind per must-fix check the agent judges),
accepted items picked until each kind of item is held (for the rows: each function, each bank, per-role and no-AI
questions, a joined row, themes, a Shadow AI question, a new bullet), and all your decisions, except a pass on an
item that has changed since (a later decision wins: `eval-build` drops it and says so). `eval-build` prints the
kinds held and names any check no planted case tests. Mistakes a script catches are tested by unit tests, not here.

**One item, one evaluator, once.** An eval run is split so that no evaluator gets two cases of the same item: an
accepted item beside its planted copy would give the mistake away. Nor a case that quotes another case's stored item
(the module's `eval_apart`).

**Tuning and exam.** A harness may name `tuning_items`: quick runs then use only those items and full runs only the others,
so a prompt is never examined on what it was tuned on (the AI RMF questions: 11 subcategories for tuning, 17 for the exam).

**Quick and full.** `--eval --quick` runs only the harness's `eval_quick` subset (one planted case per kind and a few
accepted and decided items), for trying a prompt change; the full set decides whether the change is kept. Each result
records its size, the model and the hashes of the prompts and rules file, so runs on different models can be compared
on the same cases.

**An exam is three full runs, and all three must pass** (`exam_runs` in `common.json`), because a model does not judge the
same way twice. The runs of one exam are on the same prompts, cases and gate, answered by the same model; when one of these changes,
the exam starts again. A finished exam, passed or not, is never topped up: the next full run is the first of a new one, and
until that is complete the model has no passing exam.

`eval-build` makes the accepted and planted cases again each time and keeps yours. A planted copy the script's own
checks already refuse is skipped: the eval set measures the evaluator, not the script. Case ids come from their
content and the cases are sorted by id, so nothing tells the evaluator which are planted. Nor does its input: the stored item, your
note and the draft you sent back go to the drafter only, never beside the draft the evaluator judges (beside a
planted copy, the stored item would show what was changed).

`/harness-eval <h>` runs the evaluator on the eval set and scores it: **caught** (planted or sent-back cases it
fails), **right check** (failed on one of the expected checks), **false fail** (accepted or passed cases it fails).
What it caught is also given apart for **planted** mistakes and **real** ones (drafts you sent back), because planted ones are
easier to find; the gate counts both together. Each model has its own file, `data/evals/<harness>/results/<model>.json`: the runs of
its exam, each checked against the harness's `eval_gate`, and whether it passed (a newer quick run beside it as
`<model>_quick.json`, until its next full one). No model's results replace another's. Run it after changing an evaluator prompt or to try a new model, before trusting
it. A disagreement on an accepted item may be the item's fault, not the evaluator's: you decide which.

The drafter is measured as the decisions come in: your redrafts and keeps against your passes.

## The questionnaire rows harness
One item is one AI RMF row as the client sees it: a subcategory, with the subcategories joined into it
(`questionnaire_rows.json`, `ai_rmf`). The drafter turns the bank questions into the core question per role, the Show
line, the bullets (each naming the bank questions it stands for), the bank questions left out and why, and the themes.
The evaluator sees each row as four kinds of client see it (uses AI, builds AI, both, no AI), from the real picker
(`pick_questions.ai_rows`), and judges nine checks of meaning (`data/harnesses/questionnaire_rows.json`; the prompt
lists the same numbers, a data check keeps them equal). Both agents read the shared rules
(`prompts/question_writing_rules.md`, S1–S4) and `prompts/questionnaire_rows_rules.md` (R1–R10). The person's review
decisions are not copied into them as examples: they stay in the
eval set, so the evaluator is not scored on what it was shown. The
script's checks (`rows_harness.row_problems`, `build_word_problems`, `text_problems`: each bank question used once,
words about building AI where a user reads them, ids or role tags in client text, a bullet over 25 words or cut
short, the same bullet twice) are the ones the data checks run on the committed file; a bullet that may ask who does
it or where it is recorded is a hint.

**Up to date with the banks.** Each row stores a fingerprint of the bank questions it was written from, those of its joined
subcategories included (`written_from`; `rows_harness.basis`), noted when its run starts. When a question changes in any way, a data
check fails and names the row, and `--missing` lists it. Rows you decided still need your agreement (`--replace-human`). A row that
still fits as it is needs no run: set its `written_from` to the fingerprint the data check prints. The External AI rows
carry one too; no harness writes those, so you correct them in `questionnaire_rows.json` and set the fingerprint the same way.

**The shorter questionnaire.** Most clients see a row without its bullets: a Low or Medium outcome is a short row or a
quick line, showing only the core question. So the core question must stand on its own (rule R1, evaluator
check 3, and a planted case). The client ticks the numbers of the bullets they do, so each bullet asks one thing
(S2, check 6) and has at most 25 words (the script). The harness never changes how many lines a client gets or their kinds: it cannot change
which subcategories are joined, and `tests/check_picks.py` (run after every store) pins each typical client's rows,
row kinds and required items.

## The category profiles harness
One item is one CSF or AI RMF category (41): its impacts, directness, harm, reach, the line a client reads, and the
exceptions of its subcategories ([Scoring](Scoring.md), Priority and target). Every change goes to you
(`always_review`). Both agents read `prompts/category_profiles_rules.md` (P1–P9).

- **The drafter** gets NIST's text of the category and its subcategories, and the related categories of the other
  framework (`related`), to stay consistent with them.
- **The evaluator** also sees the result as clients get it: the highest priority the category can reach, and for four
  typical clients the line as they read it and the priority. It never sees the stored item.
- **The script** (`profiles_harness.profile_problems`, the ones the data checks run) refuses a value not allowed, harm
  without `by_itself`, a placeholder of an impact not protected, an exception with no reason or that repeats its
  category, and a framework code in client text (`text_problems`).
- **A ceiling that moves** is said in the review sheet ("from High to Critical"). If you pass it, the ceiling data
  check fails until its list (`tests/check_data.py` `CEILINGS`) is changed too, on purpose.

The profiles come before the exposure rules: `priority.py` applies an exposure rule on top of a profile, only where it
raises it, so a profile change can leave a rule with nothing to raise. No profile reads the exposure rules.

## The exposure rules harness
One item is one entry of `exposure_rules.json` (10): its name, its condition on the client's answers, and which
protections it raises or only explains ([Scoring](Scoring.md), step 5). Every change goes to you (`always_review`).
Both agents read `prompts/exposure_rules_rules.md` (E1–E8). The same
protection may be in several entries when each gives its own reason.

- **Both agents** get every answer a condition can use, and every protection with NIST's text and its profile. The
  evaluator also sees what the rule changes in each profile, and the other entries' reasons for the same protection.
- **The script** (`exposure_harness.entry_problems`, the ones the data checks run) refuses an entry with no condition,
  an answer or protection that does not exist, a worst case outside `ai_holds_ip`, a framework code, and a reason word
  for word in two entries.
- **A raise that does nothing** on today's profiles, and a ceiling that moves, are said in the review sheet. A data
  check fails when a profile change leaves a stored raise with nothing to do.
- **A new entry** is named first in the harness's file (`new_entries`: its group and what it is about), then drafted
  with `--missing`.

## The AI RMF mapping harness
One item is one AI area in one function (`agent MANAGE`; 42 items): its rows, or why it has none
([AI RMF model](AI-RMF-model.md)). Every change goes to you (`always_review`), and after it is stored you accept the
mapping again ([`/ai-mapping`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/ai-mapping.md)).
Both agents read `prompts/ai_rmf_mapping_rules.md` (M1–M10). Code generation is left to the
secure development life cycle (CSF PR.PS-06).

- **Both agents** get every area's scope and threat, and every subcategory with NIST's text. Both see the rows of the
  area's other functions. Only the drafter sees the stored rows and the subcategories a person removed.
- **The script** (`mapping_harness.validate`) refuses a subcategory that is not real, not of the function, foundation or
  there twice, an "also covers" that has its own row, the harm rated in two rows (`one_row`), and a missing required
  check.
- **The eval set** has 24 accepted items and 28 planted mistakes, at least one per check. No evaluator gets two cases of
  one area, because one would give the other away.
- **The evaluator only advises:** its gate has not passed (it fails too many good items), so every change waits for the
  person. Run its exam again only with new cases, because the present ones have been used.

## The AI RMF questions harness
One item is one AI RMF subcategory, in the one bank it belongs to (foundation or areas; 72 items), with all its questions
([AI RMF model](AI-RMF-model.md), The question banks). A draft that passes is stored; what still fails waits for you. Both agents
read the shared rules (`prompts/question_writing_rules.md`, S1–S4) and `prompts/ai_rmf_questions_rules.md` (A1–A11).

- **Both agents** get NIST's outcome and suggested actions and, in the areas bank, the mapping rows to ask. Only the drafter
  sees the stored questions. Each gets the nearest questions of other subcategories (`asked_elsewhere`), picked by a script
  by shared words and area, to see what is asked already. The picker finds all seven repeats known when it was built.
- **The script** (`questions_harness.validate`) refuses a row or role that is not real, a row nobody asks, too many
  questions, a sentence that starts with "Who ..." or asks where something is kept, the clearest words about building AI
  in a user's question, "your AI" to an organisation with no AI, and the same question in two subcategories. Softer
  wording is a hint.
- **Afterwards, the rows.** A questionnaire row names its questions by number. The review sheet says which row has to be
  redrafted.
- **Data check:** every stored question keeps passing the script's checks.

## The External AI questions harness
One item is one CSF subcategory External AI covers (12), with its one or two questions ([External AI](External-AI.md)). Every
change waits for you (`always_review`). Both agents read `prompts/question_writing_rules.md` (S1–S4, shared) and
`prompts/external_ai_questions_rules.md` (E1–E6); the ten checks are these rules, in order.

- **Both agents** get the CSF outcome, your threat, and CSET's question on the outcome (`already_asked`), so they ask only
  what AI outside adds. Each gets the nearest questions of all three sheets (`asked_elsewhere`). Only the drafter sees the
  stored questions. A threat still to be reviewed is not an item.
- **The script** (`external_harness.validate`) refuses more than two questions, a sentence that starts with "Who ..." or asks
  where something is kept, "your AI", "your agents" or "your models", a framework code, and a question asked word for word
  elsewhere. The wording every question harness refuses is in `data/harnesses/common.json` (`question_words`).
- **Afterwards, the points.** The client ticks points (`questionnaire_rows.json` `external`), not the questions. The review
  sheet shows them beside each change: they have to follow, and you approve them. A data check names the rows that have not
  followed yet (`written_from`, as for the questionnaire rows).
- Threat, impact and why it matters more stay yours, in `questions_external.xlsx`; the harness never changes them.

## The dependency tree harness
One item is one category, or one whole function, with every link into it (51). Every change waits for you
(`always_review`). What a link is, the agents' input and the script's checks: [Roadmap dependencies](Roadmap-dependencies.md).
**The evaluator only advises:** its gate has not passed. It finds wrong links well, but which missing link matters is a close
call: it asks for more than you do, mostly between outcomes of one category. Run its exam again only with new cases, because the
present ones have been used.

## What a run costs
An agent costs about 70,000 to 105,000 tokens whatever the size of its part, so few, large parts are cheapest. A draft run
takes one drafter and one evaluator per part, and up to one more of each when something fails; a check-only run or an eval run
takes one evaluator per part, and an exam is three eval runs. `next` shows the number of parts before any agent runs. Claude tells you the number of agents and
the likely tokens before each run, and waits for your yes.

## Run it
```bash
.venv/bin/python ./scripts/harness.py list
.venv/bin/python ./scripts/harness.py start questionnaire_rows --tag t1 --ids "MAP 1.1" \
    --drafter-model <model id> --evaluator-model <model id> --replace-human
.venv/bin/python ./scripts/harness.py next questionnaire_rows --tag t1      # repeat after each agent step
.venv/bin/python ./scripts/harness.py start questionnaire_rows --tag c1 --check --evaluator-model <model id>
.venv/bin/python ./scripts/harness.py review import questionnaire_rows       # after you saved the sheet
.venv/bin/python ./scripts/harness.py eval-build questionnaire_rows
.venv/bin/python ./scripts/harness.py start questionnaire_rows --tag e1 --eval --quick --evaluator-model <model id>
```
In Claude Code: `/harness questionnaire_rows MAP 1.1`, `/harness-eval questionnaire_rows`.

**Check only** (`--check`, all items or the ids named): the evaluator judges what is stored, with no drafter, to audit
items that were never through the harness. Nothing stored changes. What it fails joins the review sheet with no draft
(the Draft cell says so) beside its reasons; you decide pass (it is fine as it is: stored as yours) or redraft (your
note goes to the drafter with `--redraft`). Items already waiting for your review are left out.

**Re-check** (`--recheck`): after the rules or checks change, the evaluator judges again the lines waiting in the
review sheet that you have not decided, so you review against current reasons. Lines already judged under the current
checks are skipped (`--current-too` re-judges them as well). Only reasons change, and the draft then counts as
written from today's bank questions (`written_from`), since it was judged against them: no decision is made and nothing
stored changes. A check-only line that now passes leaves the review (fine as stored); a draft that now passes says so
in the sheet, and you choose pass (store it) or keep_old.

## With any model
`scripts/harness_driver.py` runs a harness or an exam without Claude Code: it calls the models you name through LiteLLM and saves
their replies where `harness.py` asks. For the maintainer only: never in a client run, never in the package.

1. **Install it:** `.venv/bin/pip install -r requirements-maintain.txt`.
2. **Choose the models** in `data/harness_models.json`: one drafter and one evaluator per harness, by LiteLLM's name
   (`provider/model`). None is set until you choose. The limits are there too: `max_cost_usd` per run, and `max_run_tokens`
   where the cost is not known (a local model; the driver says so). An exam is three runs, each with its own limit.
3. **Set the address and the key** as environment variables, never in a file: `HARNESS_API_BASE` (Ollama, or a gateway; not
   needed for a provider) and `HARNESS_API_KEY`. Both go to the drafter and the evaluator. For two providers, leave them unset
   and set each provider's own (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`), which LiteLLM reads.
4. **Run the exam, then the harness:**
```bash
.venv/bin/python ./scripts/harness_driver.py exam questionnaire_rows --quick    # one small run, to see that it works
.venv/bin/python ./scripts/harness_driver.py exam questionnaire_rows            # the exam: three full runs
.venv/bin/python ./scripts/harness_driver.py run questionnaire_rows --tag t1 --ids "MAP 1.1" --replace-human
```
**With Ollama** (`"evaluator": "ollama_chat/<model>"`). Its default context is too short for these prompts and it cuts them
without saying so: start it with a longer one, as below.
```bash
OLLAMA_CONTEXT_LENGTH=65536 ollama serve      # leave it running, and go on in a second terminal
```
```bash
export HARNESS_API_BASE=http://localhost:11434
```
**With a provider** (`"evaluator": "openai/<model>"`, or `anthropic/<model>`, ...). `read` keeps the key out of the shell's history:
```bash
read -rs HARNESS_API_KEY && export HARNESS_API_KEY
```

- **No exam, no run.** The AI RMF questions and the questionnaire rows store passing drafts without you, so their evaluator needs a
  passing exam on today's prompts. For the other harnesses, where every draft waits for you, the driver only warns. The exam
  always does its three runs, even when the first fails: they show how close the model is. It
  measures the evaluator only; the drafter is measured by your decisions.
- **Stopped?** The same command carries on: after an interruption, a failed call, or a limit you raised. A limit is checked
  before each call, so a run can pass it by one call.
- **One model per run.** There is no fallback. If the provider answers with another model than before, or than in the
  exam, the run stops. For Ollama, LiteLLM reports the name you asked for, so a changed local model does not show.
- **What is recorded:** per agent, the model asked for, the one the provider reported, the calls, tokens and cost (`used`, in the
  judgement record or the exam's result). Errors show their kind only: a provider's message can repeat the key.

## Adding a harness
The order (`DESIGN_RULES.md`, Harnesses 5–8), in a fresh session:
1. **Rules first.** Gather the sessions and PRs where the decisions were made; write the rules file from them, with
   worked examples from those decisions only, and have the person review it as text. Where decisions conflict, the
   latest wins.
2. **Check the golden items.** Put every rule a script can check into the module (`validate` or `hints`); the person
   decides each flagged item before the eval set is built.
3. **Build** the pieces below, then the eval set, a quick eval to tune the prompts, and one full eval at the end.

The pieces:
1. Its file, `data/harnesses/<harness>.json`: its module, item, prompts (and its rules file or files), checks, batch size,
   folders (constants in `scripts/config.py`), eval set, its quick subset and gate.
2. A module with the hooks: `all_ids`, `missing_ids`, `current` (the stored value and who decided it), `prepare` (the
   drafter's input; optionally with `written_from`, a fingerprint per item of what it is written from, which no agent sees and
   `store` gets back), `validate` (the script's checks), `views` (what the evaluator sees beside the draft), `show` (the
   review sheet's text), `store`, `eval_cases`; optionally `hints` (what its script suspects, for the evaluator),
   `flags` (what a draft would change, for the review sheet only), `eval_group` and `eval_apart` (which eval cases no
   evaluator may get together) and
   `covers` (the kinds of item an item is, for the eval set's coverage), `basis` (what an item is written from, as a
   short code: `eval-build` drops a draft you sent back once that has changed, because it can't be judged fairly).
3. The rules file both agents read, with its must-fix list and worked examples, as the rules stand now; the drafter's and evaluator's prompts; the evaluator's
   `## The checks` numbered as in its file.
4. Its eval set (`eval-build`), a first eval run, and the tests.
