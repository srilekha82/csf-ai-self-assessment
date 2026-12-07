# Building the AI banks

Covers: `.claude/commands/ai-mapping.md`, `.claude/commands/build-ai-bank.md`, `scripts/parse_ai_rmf_sources.py`,
`scripts/prepare_ai_bank.py`, `scripts/record_bank.py`, `scripts/ai_mapping.py`, `scripts/ai_questions.py`,
`scripts/ai_bank_common.py`, `scripts/check_freshness.py` (`--ai-bank`), `prompts/ai_*.md`, `data/ai/parse_config.json`,
`data/ai/bank_build/`

For the maintainer: the AI mapping, the two AI RMF banks and the External AI bank. Agents write, a second agent
checks, a person reviews.

## The flow
_To fill: Mermaid diagram (sources → mapping → questions → evidence → External AI, with your review steps). May split
the mapping into its own page if crowded._

## The mapping
_To fill: one area at a time; you review and accept._

## Questions
_To fill: the pilot; the generator and evaluator loop; two turns at most._

## Evidence lines
_To fill: writer and checker; the generic fallback line._

## External AI
_To fill: threats you accept, then questions._

## What needs redoing
_To fill: the freshness gate; the age a client run checks._
