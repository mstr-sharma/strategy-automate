"""Spec checks and builder steps for "time_attributes" (a dashboard-level Quarter / Month / ... of a date)."""
import _hermetic  # noqa: F401  (first: isolates the suite from the operator's environment)
import copy
import os
import sys
import unittest

_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "strategy-dashboard", "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, os.path.normpath(_SCRIPTS))

from sdc.build import Builder  # noqa: E402
from sdc.session import time_attribute_forms, time_attribute_name  # noqa: E402
from sdc.spec import Names, check_data, check_structure  # noqa: E402
from test_dashboard_build import FakeConn  # noqa: E402

NEW_ID = 'ABCDEF' * 5 + 'AB'   # the id the fake server gives the new time attribute
SPEC = {
    'name': 'T', 'dataset': {'id': 'D' * 32, 'name': 'DS'},
    'time_attributes': [{'attribute': 'Year Month', 'types': ['Quarter']}],
    'pages': [{'id': 'p', 'title': 'P', 'layout': 'freeform', 'items': [
        {'id': 'k', 'type': 'iconic_kpi', 'metric': 'Premium Amount', 'trend': 'Year Month Quarter', 'box': [0, 0, 50, 30]}]}],
}


class TimeAttributes(unittest.TestCase):
    def names(self):
        from test_dashboard_build import AVAILABLE
        return Names(copy.deepcopy(AVAILABLE))

    def test_name_convention(self):
        self.assertEqual(time_attribute_name('Allowance Date', 'Quarter'), 'Allowance Quarter')
        self.assertEqual(time_attribute_name('Snapshot', 'Month'), 'Snapshot Month')

    def test_forms_per_type(self):
        src = {'id': 'A1', 'name': 'Paid Date'}
        self.assertEqual([f['n'] for f in time_attribute_forms('Quarter', src)], ['ID', 'DESC', 'DATE'])
        self.assertEqual([f['n'] for f in time_attribute_forms('Year', src)], ['ID'])
        with self.assertRaises(ValueError):
            time_attribute_forms('Fortnight', src)

    def test_structure_rejects_bad_entries(self):
        bad = dict(SPEC, time_attributes=[{'attribute': 'Year Month', 'types': ['Fortnight']}, {'types': []}])
        problems = check_structure(bad)
        self.assertTrue(any('Fortnight' in x for x in problems))
        self.assertTrue(any('time_attributes[1]' in x for x in problems))
        self.assertEqual(check_structure(SPEC), [])

    def test_new_name_resolves_and_unknown_source_is_reported(self):
        self.assertEqual(check_data(SPEC, self.names()), [])
        bad = dict(SPEC, time_attributes=[{'attribute': 'No Such Date', 'types': ['Quarter']}])
        self.assertTrue(any('No Such Date' in x for x in check_data(bad, self.names())))

    def test_existing_name_is_reported(self):
        n = self.names()
        n.attributes['Year Month Quarter'] = {'name': 'Year Month Quarter', 'id': 'X'}
        self.assertTrue(any('already exists' in x for x in check_data(SPEC, n)))

    def test_build_creates_renames_and_uses_it(self):
        class Conn(FakeConn):
            def task(self, params):
                if params['taskId'] == 'mojoRWManipulation' and 'addDAToDataset' in params['params']:
                    super().task(params)
                    return '{"bs":"BS1","x":{"n":"Year Month (Quarter)","did":"' + NEW_ID + '"}}'
                return super().task(params)
        conn = Conn()
        Builder(conn, copy.deepcopy(SPEC), log=lambda *_: None).run(verify=False)
        acts = [a for e in conn.edits for a in e['actions']]
        add = next(a for a in acts if a['act'] == 'addDAToDataset')
        self.assertEqual(add['name'], 'Year Month (Quarter)')
        self.assertTrue(add['isTokenStream'])
        ren = next(a for a in acts if a['act'] == 'updateDA')
        self.assertEqual((ren['attrId'], ren['name']), (NEW_ID, 'Year Month Quarter'))
        self.assertIn(NEW_ID, [a.get('unitId') for e in conn.edits for a in e['actions']
                                           for a in (a.get('actions') or [a])])


if __name__ == '__main__':
    unittest.main()
