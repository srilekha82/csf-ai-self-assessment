# /build-csf-bank

Builds or refreshes the six CSF 2.0 question banks from CISA's CSET (scripts only, no agent).
No argument. How it works: `wiki/Building-the-CSF-banks.md` (read only if the user asks).

Tools: Bash, Read. Working directory: repo root. Say little: the script summary lines and the final report. Never
parse or pick questions inline.

Regression check only (the user asks for it): `.venv/bin/python ./scripts/build_csf_bank.py --check`, report, stop.

## 1 — CSET path
`~/workstuff/cset` unless the user says otherwise (expand `~`). If it does not exist, clone it there and tell the user:
`mkdir -p ~/workstuff && git clone --filter=blob:none --sparse https://github.com/cisagov/cset.git ~/workstuff/cset && git -C ~/workstuff/cset sparse-checkout set CSETWebApi/CSETWeb_Api/CSETWebCore.UpgradeLibrary/VersionUpgrader/SQL`

## 1b — What is out of date
`.venv/bin/python ./scripts/check_freshness.py --csf` (`--cset-path <cset_path>` if not the default). Show the user both
lines (NIST reference data, banks against CSET).

NIST reference data stale or never refreshed: ask the user whether to refresh it. NIST blocks automated downloads, so
they download it: https://www.nist.gov/cyberframework/csf-20-informative-references, "Download English (xlsx)", saved
as `data/csf/source/csf2.xlsx`. Then `.venv/bin/python ./scripts/parse_csf_source.py --output ./data`. If they
decline, note it and continue.

## 2 — Extract candidates
`.venv/bin/python ./scripts/extract_cset_candidates.py --cset-path <cset_path>` ("up to date" is fine). If it reports
"could not update CSET repo", relay the message and stop. `--force` only if the user asks.

## 3 — Build the banks
`.venv/bin/python ./scripts/build_csf_bank.py`

## 4 — Report
Relay the build's summary line. Do not re-read the bank files unless the user asks.
