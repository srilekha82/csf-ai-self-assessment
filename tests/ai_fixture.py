"""The questionnaire template the AI tests write into (tests/fixtures/ai/), for the unit tests.

The AI rules, areas and mapping are frozen with the other rule files (tests/fixtures/rules/ai/, tests/frozen_rules.py),
for the scripts the tests start too. This module keeps the one file that is not a rule file: importing it points every
script module at the frozen copy of the questionnaire template. The data checks (check_*.py) still test the real files.
Refresh the copy only on purpose, when a test needs what it lacks.
"""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ai_bank_common, ai_external, ai_mapping, ai_questions, check_freshness, config  # noqa: E401,E402
import intake, pick_questions, prepare_ai_bank, priority, record_bank, sheet_io, write_questionnaire  # noqa: E401,E402

FIXTURE = HERE / "fixtures" / "ai"
FILES = {"QUESTIONNAIRE_TEMPLATE": "questionnaire_template.xlsx"}
for module in (config, ai_bank_common, ai_external, ai_mapping, ai_questions, check_freshness, intake,
               pick_questions, prepare_ai_bank, priority, record_bank, sheet_io, write_questionnaire):
    for name, file in FILES.items():
        if hasattr(module, name):
            setattr(module, name, FIXTURE / file)
