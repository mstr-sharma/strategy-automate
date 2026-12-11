"""Every spec in examples/ passes the offline spec checks.

The examples are proofs that features work, rebuilds of real dashboards and templates for new specs (README, "Contents"),
so a builder change must not make any of them invalid. A new file in examples/ is picked up automatically.
"""
import _hermetic  # noqa: F401  (first: isolates the suite from the operator's environment)
import os
import sys

_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "strategy-dashboard", "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, os.path.normpath(_SCRIPTS))
import json
import unittest
from pathlib import Path

from sdc.spec import check_structure

EXAMPLES = sorted((Path(__file__).parent.parent / 'skills' / 'strategy-dashboard' / 'examples').glob('*.json'))


class Examples(unittest.TestCase):
    def test_found(self):
        self.assertTrue(EXAMPLES, 'no specs found in examples/')

    def test_every_example_is_clean(self):
        for path in EXAMPLES:
            with self.subTest(example=path.name):
                self.assertEqual(check_structure(json.loads(path.read_text(encoding='utf-8'))), [])


if __name__ == '__main__':
    unittest.main()
