# Scoring

Covers: `.claude/commands/score.md`, `scripts/score.py`, `scripts/answers.py`, `scripts/priority.py`,
`data/common/scoring_rules.json`, `data/common/document_catalogue.json`,
`data/common/exposure_rules.json`, `data/csf/category_profiles.json`, `data/ai/category_profiles.json`,
`data/common/profile_sheets.json`, `data/common/report_style.json` (`review_fills`),
`templates/csf_org_profile_template.xlsx`, `templates/ai_rmf_profile_template.xlsx`

Stage 2, once the check of the answers (the first step of `/score`, [Checking the answers](Checking-the-answers.md)) saved `filled_questionnaire_<Org>.xlsx`: a script turns the answers into the two
self-rated profiles, NIST's CSF 2.0 Organizational Profile and the AI RMF profile, as drafts. A person reviews them;
on their OK the script copies them to their final names, the only files the reports (Stage 3) read. Fixed rules, no
agent: the rules are in `scoring_rules.json`, the category profiles and `exposure_rules.json`; the words written into
the profiles in `profile_sheets.json`. Changing one changes the results.

## The level
Every outcome gets a level, quick lines included. A line is rated on its **effective cells** (`answers.py`, shared
with the answer check; `scoring_rules.json` `effective_cells`): a quick line left blank takes its category row's
Status, Done by, How often, Who, Evidence and Note ("Rated with its category (PR.PS)" in its Notes); one set the same
or lower fills its blanks from the category row; one set higher takes none ("Rated on its own"); under a Not
applicable category row, a blank quick line is Not applicable. The level is the Status as a number (0 to 4: 0 Not
done, also when not known; 1 Done informally, 2 Written down, 3 Done with records, 4 Measured and improved), lowered
where the answer does not support it (`scoring_rules.json` `evidence_lowering`):

| Status | Needs | Else |
|---|---|---|
| 2 and up | Done by and How often (and What you do on a row with numbered points), and a written document in Evidence: an ID of a policy, procedure or plan (from our catalogue, D…, or the client's own, Y…, of one of those Kinds) | 1 |
| 3 and up | A record in Evidence (an R… ID, or a Y… document of Kind Record), not only what the prefill put there (`prefill_cells.json`); Who does it; and How often not "No set schedule" | 2 |

An ID counts only when its Have it? is Yes or Partly (`evidence_lowering` `held`); No or blank does not, nor does a Y… document with no Kind. Only IDs count: text
besides them never does, because fixed rules cannot judge it (it is kept, as written, in the profile's evidence). A level 4 that passes stands, marked for review
(`review_from_level`). In the profile, the Current Status cell of a lowered level is filled `lowered` and of a level 4
claim `level_4_review` (`report_style.json` `review_fills`); the row's Notes say why ("Level lowered from 3 to 2: no
set schedule."). Not applicable: Included No, the Note as the Rationale, the rest blank. Scoring also writes
`priority_scored.json`, the priorities with the AI usage sheet. A joined row
(GOVERN 1.3 + 4.2) gives both outcomes the same values, and each one's Notes name the other.

## Priority and target
One method for CSF and AI RMF rows (`scripts/priority.py`). The questionnaire
asks no impact: the priority comes from the intake, the AI usage sheet and fixed data about each category.

1. **The worst case**, per impact (data, operations, people, assets), 1 to 4, from the intake answers
   (`scoring_rules.json` `answer_levels`): data from the most sensitive data held, counting data held for others by
   its own kind (IP 4; regulated or confidential 3; internal 2; public 1); operations from the shortest committed
   recovery time (minutes 4; hours or a day 3; longer or none set 2), raised to at least 3 or 4 when others' work or
   essential services stop if yours does; people from who can be harmed (injury or loss of life 4; customers 3;
   staff only 2); assets starts from operations, plus 1 for access into others' systems and plus 1 for physical
   equipment. All kept within 1 to 4.
2. **The category profile** (`category_profiles.json`, one per CSF 2.0 and AI RMF category, the same for every
   client): which impacts a gap harms; how directly (`by_itself`; `with_another`, one other control failing too;
   `through_others`, it only shapes other controls), which lowers the worst case by 0, 1 or 2 (`directness_steps`);
   and how far the harm reaches (`inside` 2, `outside` 3, `irreversible` 4: the cap, `reach_caps`). A subcategory
   whose own NIST text says otherwise is an exception, with its reason.
3. **Severity** per impact = max(1, min(worst case - directness step, reach cap)); the row's priority is the highest
   (1 Low, 2 Medium, 3 High, 4 Critical).
4. **Governance**: GV (CSF) and GOVERN (AI RMF) rows count as `with_another` when the client is regulated, in
   finance, healthcare or OT, holds ISO 27001 or PCI DSS, or others' essential services rely on it (`governance`).
5. **Exposure rules** (`exposure_rules.json`): an answer that makes a gap do more harm for this client (agents or
   MCP tools, RAG, a model, AI used without approval ...) raises the protections it names (closer to harm, or
   reaching further), never past the worst case; one that only shows why a protection matters adds that reason and
   changes nothing. AI that holds the client's IP or data (`ai_holds_ip`) sets the data worst case to 4 on its
   protections only.
6. **AI RMF rows and the AI usage sheet**: when AI is in use, the worst case is limited to the highest each usage
   gives (`ai_usage_limits`; assets never below operations); an impact any usage leaves blank is not limited. With no usage listed, the intake's worst case is used
   and GOVERN 1.6 is lowered to 1 ("no AI usage listed in the AI usage sheet").
7. **External AI rows** take their CSF outcome's priority and target.

**Level, target and priority.** The level is a condition: what is in place (3 means done with records). The target
is the level to aim for, from the threats the client is exposed to, its answers and its obligations. The priority is
how soon to get there.

**Target:** Critical 4, High 3, Medium 2, Low 1 (`target_by_priority`). **Minimum target**
(`minimum_target`): when the governance condition holds (regulated; finance, healthcare or OT; ISO 27001 or PCI DSS;
others' essential services rely on it), every Medium or higher CSF outcome aims for at least 3, done with records; its
priority does not change, and the Notes say why ("Aims for at least level 3 (done with records) because: ...").
CSF only (`frameworks`): the obligations behind it are mature for security, not yet for AI governance, so AI RMF rows
keep their target from priority (a High AI RMF row still aims for 3).
Target Policies (CSF) and the first line of Target State (AI RMF) are what that level requires (`target_levels`).
The roadmap orders by priority, then by gap.

**Ceilings, decided on purpose.** A row whose harm stays inside the organisation is at most Medium (the reach cap).
AI RMF rows are at most High, the watch items MEASURE 2.6 and MANAGE 2.4 included. The third-party raise on GOVERN 6.1
changes the result only at worst case 3. The AI usage sheet only lowers the worst case. The data check
`tests/check_data.py` (`test_each_category_can_reach_only_its_decided_ceiling`) works out each category's highest
possible priority, every answer at its worst and every exposure rule holding, and fails when a change moves one:
update its list only when the new ceiling is meant.

The Rationale of an included row is its category's simple line, filled from the intake ("If the personal, payment
or health data you hold is not protected ..."). The Notes start with the priority and target, then why: the worst
case and the answers behind it, the AI usages that limit it, how the protection leads to harm, an exception's reason
and each exposure rule that holds (raised, already at the top, or no change). The Notes are for the reviewer; the
report shows the same reason in plain words (`profile_sheets.json` `reason_texts.plain`), with a line saying when
the reach cap decided the priority ("The harm stays inside your organisation, so at most Medium").

**Known limitations.** The checks look at whether an answer is there, not at how good it is: vague evidence passes,
a level 4 claim is only marked for review, and evidence counts as SoA text only when it matches the prefill exactly.
With a [local model](Local-model.md) set, a document or record named in typed text counts, and words that disagree with
the Status are reported; it reads what is named, not how good it is, so the reviewer still reads the rows.

**Justified Critical.** A row is Critical only when one of its impacts is at 4 for this client, the gap leads to harm
by itself, and the harm can be irreversible. `score_note.md` lists every Critical row with where each of those three
came from, flags those made Critical by an exception or an exposure rule for review, and reports how many rows each
exposure rule raised. There is no cap on how many rows are Critical.

## What goes where
Function and category rows stay headings, as the templates have them; there is no roll-up. Rows outside the client's
scope keep the template's values.

Both templates carry each subcategory's outcome text exactly as `data/csf/csf2_core.json` and
`data/ai/ai_rmf_core.json` have it, the one wording the questions, the banks and the dependency tree also read. NIST's
own AI RMF template reworded most outcomes and its CSF template dropped "external" from GV.OC-04; both were corrected
to the core JSON, and a data check keeps them in step.

| CSF profile | From |
|---|---|
| Included, Rationale | Yes, the category's simple line |
| Current and Target Priority | the priority |
| Current Status | the level |
| Current Policies | the written documents in Evidence, by title ("D05 Access control policy") |
| Current Internal Practices | Done by, How often and the points done in words ("Staff by hand, quarterly. Done: …"; "(rated with its category)" when so) |
| Current Roles | Who does it |
| Current References | the ISO 27001 controls the crosswalk maps to the row that the SoA lists, else "Not available" |
| Current Evidence | the records in Evidence, by title, and any free text |
| Target CSF Tier, Target Policies | the target and what it requires |
| Target Practices | the row's bullets, else NIST's examples |
| Target Roles | Suggested team |
| Target References | ISO 27001 Annex A controls of the crosswalk; PCI DSS if held |
| Notes | priority, target and why, rated with its category or on its own, the level lowered or for review, the joined row |
| Considerations | the External AI answer for the same outcome: "External AI (threat): level n." |

| AI RMF profile | From |
|---|---|
| Included, Rationale | from `ai_scope.json`: asked, Yes, the category's simple line; not asked, No, the stored reason; the template's own Included values are cleared first, so a row scoring does not fill stays blank |
| Priority | the priority |
| Applicability Layer | from the role: User, Developer, or Shared for both; blank when no role was asked (no AI in use, or not sure) (`applicability`) |
| Current and Target Maturity | the level and the target |
| Current State | the practices in words (as Current Internal Practices), and "Who does it: ..." |
| Target State | what the target requires, the bullets, "Evidence: ..." (the row's Show line) |
| Current Evidence | the documents in Evidence, by title, and any free text |
| Notes | as on the CSF profile |

## Files
In the run folder: `csf_profile_<Org>_self_rated_draft.xlsx`, `ai_rmf_profile_<Org>_self_rated_draft.xlsx`,
`profile_data_draft.json` (for each outcome what the reports show: the owner, the client's Who does it or else the
Suggested team; what to do; the proof; the references; the priority and target line, the simple line, the reasons and the AI
usages behind it (the answer that set each one's level, its area and the area's AI threat), for the report's
window; whether it was rated with its category, and which; for a client with AI, how many AI usages were listed; and the External AI answers, kept even when the CSF row is Not
applicable, as is that CSF row's owner and references, which the External AI step in the roadmap shows) and
`score_note.md` (counts, the rows lowered and the level 4 claims for review, the Critical rows, the outcomes left
out, by subcategory id, and the exposure rules met; row ids, never the answers). A rerun
replaces only these. `--accept` copies the drafts to `csf_profile_<Org>_self_rated.xlsx`,
`ai_rmf_profile_<Org>_self_rated.xlsx` and `profile_data.json` (each written under a temporary name, then all
renamed into place, so a failure part-way leaves no half-written file); it refuses if the filled workbook changed after the
drafts were made (score again and review the new drafts). The script stops, writing nothing, without the filled workbook ("check
the answers first"), with one from another run, or with a row without a valid Status.
The file names, the profile templates and their sheets are in `scripts/config.py` (`RUN_FILES`, `PROFILE_TEMPLATES`,
`PROFILE_SHEETS`), like every other path.

## Tests
`tests/test_answers.py` tests the effective cells and the checks line by line. `tests/test_score.py` runs the script
on the sample run (it has a category row with a blank quick line and a raised one) (`tests/fixtures/sample_run/`), accepts it and compares both
profiles with `expected/` cell for cell, values and fills, and the profile data, score note and
`priority_scored.json` as they are, against the frozen rules in `rules/`. The sample's
priorities and targets are worked out by hand in the test (`SAMPLE_PRIORITIES`), and the priority method is tested
fact by fact (`PriorityRules`). `tests/check_data.py` checks the category profiles, exceptions, exposure rules and
answer levels.

## Run it
With Claude: `/score runs/<Org>_<date>` (it scores, asks you to review the drafts, then accepts them).

With Python:

```bash
.venv/bin/python ./scripts/score.py runs/<Org>_<date>
.venv/bin/python ./scripts/score.py runs/<Org>_<date> --accept
```
