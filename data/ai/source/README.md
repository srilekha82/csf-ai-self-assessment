# AI RMF sources

`AI_RMF_Playbook.pdf` and `NIST.AI.100-1.pdf` are committed (NIST, US government works, not under copyright). To
refresh one, download it and save it here under the exact name below. SHA-256 values and download URLs are in
`data/metadata.json`; `check_freshness.py --ai-bank` compares them.

| File | Where from |
|---|---|
| `AI_RMF_Playbook.pdf` | https://airc.nist.gov/airmf-resources/playbook/ |
| `NIST.AI.100-1.pdf` | https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf |

`parse_ai_rmf_sources.py` turns the Playbook into `data/ai/ai_rmf_core.json`, which the AI RMF mapping, banks and
evidence prompts are built from. Answering a questionnaire needs neither PDF.
