"""The unit tests read the frozen rule files (tests/frozen_rules.py), in this process and in the scripts they start;
the real files are not read. Every rule file config.py marks with _rules() has a frozen copy."""
import frozen_rules  # noqa: F401  (first: the frozen rule files, tests/fixtures/rules/)
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import config  # noqa: E402

FROZEN = ROOT / "tests" / "fixtures" / "rules"
# every constant config.py defines with _rules(...)
MARKED = re.findall(r"^([A-Z_]+) = _rules\(", (ROOT / "scripts" / "config.py").read_text(encoding="utf-8"), re.M)


class FrozenRules(unittest.TestCase):
    def test_every_marked_rule_file_is_its_frozen_copy(self):
        self.assertGreaterEqual(len(MARKED), 9)
        for name in MARKED:
            path = getattr(config, name)
            self.assertTrue(path.is_relative_to(FROZEN), f"{name}: {path}")
            self.assertTrue(path.is_file(), f"{name}: no frozen copy at {path}")

    def test_a_script_the_tests_start_reads_the_frozen_copies_too(self):
        code = "import sys; sys.path.insert(0, 'scripts'); import config; print(config.PREFILL_RULES)"
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        self.assertEqual(Path(out), FROZEN / "common" / "prefill_rules.json")


if __name__ == "__main__":
    unittest.main()
