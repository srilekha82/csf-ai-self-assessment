# Building the CSF banks

Covers: `.claude/commands/build-csf-bank.md`, `scripts/parse_csf_source.py`, `scripts/extract_cset_candidates.py`,
`scripts/build_csf_bank.py`, `scripts/check_freshness.py` (`--csf`), `data/csf/source/csf2.xlsx`, `data/csf/banks/`,
`data/csf/bank_build/`

For the maintainer: rebuilding the six CSF banks from NIST's file and CSET. Scripts only, no agent. Run
`/build-csf-bank`. Where the questions come from and why: [CSF track](CSF-track.md).

## The flow
Colour key: [Architecture](Architecture.md#how-to-read-the-diagrams).

```mermaid
flowchart TD
    B["/build-csf-bank"]:::cmd --> CF["check_freshness.py --csf<br/><small>NIST reference data age; banks vs CSET</small>"]:::script
    NIST([csf2.xlsx, downloaded by you from NIST]):::file --> PC["parse_csf_source.py<br/><small>only when NIST's file is refreshed</small>"]:::script
    PC --> CORE([csf2_core.json, crosswalks/]):::file
    CF --> EX[extract_cset_candidates.py]:::script
    SQL([CSET SQL files, your local copy]):::file --> EX --> CAND([cset_candidates.json]):::file
    CAND --> BB[build_csf_bank.py]:::script
    CORE --> BB
    RULES([bank_rules.json]):::file --> BB
    BB --> BANK([question_bank_&lt;sector&gt;.json × 6]):::file

    classDef cmd fill:#e5e7eb,stroke:#6b7280,color:#111
    classDef script fill:#dbeafe,stroke:#2563eb,color:#111
    classDef file fill:#f9fafb,stroke:#9ca3af,color:#111
```

## The steps
| Step | What it does | Detail |
|---|---|---|
| CSET copy | Clones CISA's public CSET repo (SQL folder only) to `~/workstuff/cset` the first time | [`/build-csf-bank`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/.claude/commands/build-csf-bank.md) step 1 |
| What is out of date | The age of NIST's reference data, and the banks against CSET | [`check_freshness.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/check_freshness.py) `--csf` |
| NIST refresh (when stale) | You download NIST's "Download English (xlsx)" (NIST blocks automated downloads); it is parsed into the subcategories and the ISO 27001 and PCI DSS crosswalks | [`parse_csf_source.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/parse_csf_source.py) |
| Candidates | Replays CSET's SQL migrations into every CSET question linked to CSF 2.0; skipped when CSET has not changed | [`extract_cset_candidates.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/extract_cset_candidates.py) |
| Banks | All six sector banks at once, by the rules in `bank_rules.json` | [`build_csf_bank.py`](https://github.com/srilekha82/csf-ai-self-assessment/blob/main/scripts/build_csf_bank.py) |

## When to rebuild
- CSET changed a question, NIST published a new CSF file, or a bank passed its age limit (183 days; a client run
  stops and names `/build-csf-bank`).
- **Regression check** (writes nothing): `build_csf_bank.py --check` builds the banks in memory and compares them
  with the committed ones.
- After a rebuild, run the data checks ([Making changes](Making-changes.md#tests-and-data-checks)).
