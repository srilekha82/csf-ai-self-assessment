"""Points the unit tests, and every script they start, at the frozen copies of the rule files (tests/fixtures/rules/,
laid out like data/; config.py marks which files with _rules()).

The unit tests check the code, so they must not change when the real rules do: a change of structure either updates
the copy here on purpose or fails the tests. The data checks (check_*.py) do not import this module: they test the
real files. Import it first, before config or any script module, in every test module (and in ai_fixture.py and
ai_bank_modules.py). It refuses if config was already read with the real files.
"""
import os
import sys
from pathlib import Path

FROZEN = Path(__file__).resolve().parent / "fixtures" / "rules"
if "config" in sys.modules and sys.modules["config"].FROZEN_RULES != str(FROZEN):
    raise RuntimeError("config was imported before tests/frozen_rules.py: import frozen_rules first")
os.environ["CSF_AI_FROZEN_RULES"] = str(FROZEN)
