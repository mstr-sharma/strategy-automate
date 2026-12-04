"""date_preset / dyn_date match datePreset / dynDate in the JS client.

tests/fixtures/dashboard/date_presets.json holds what the JS client returns for each preset on a few fixed dates (month ends, a
leap day, a Sunday, New Year's Eve). The parity harness can't cover these: the JS counts from new Date(), not a fixed
clock. Regenerate with: node tests/fixtures/dashboard/date_presets.js
"""
import _hermetic  # noqa: F401  (first: isolates the suite from the operator's environment)
import os
import sys

_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "strategy-dashboard", "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, os.path.normpath(_SCRIPTS))
import datetime
import json
import unittest
from pathlib import Path

from sdc.util import date_preset

CASES = json.loads((Path(__file__).parent / 'fixtures' / 'dashboard' / 'date_presets.json').read_text())


class DatePreset(unittest.TestCase):
    def test_matches_js(self):
        for c in CASES:
            with self.subTest(today=c['today'], spec=c['spec']):
                self.assertEqual(date_preset(c['spec'], datetime.date(*c['today'])), c['want'])

    def test_unknown(self):
        with self.assertRaises(ValueError):
            date_preset('fortnight')


if __name__ == '__main__':
    unittest.main()
