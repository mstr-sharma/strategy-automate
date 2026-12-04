"""Map items and the chapter filter panel: spec checks and the builder against the fake server.

The example is "Executive Overview - Profitability" (built 2026-12-01 on Shared Studio): a KPI, a bubble map of cities and
three filters (Region drop-down, Order Date slider, Profit Ratio slider), plus a cascade and a date qualification.
"""
import _hermetic  # noqa: F401  (first: isolates the suite from the operator's environment)
import os
import sys

_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "strategy-dashboard", "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, os.path.normpath(_SCRIPTS))
import copy
import unittest

from sdc.build import Builder
from sdc.spec import Names, check_data, check_structure
from test_dashboard_build import FakeConn, acts

LAT, LNG, ID = 'F' + '1' * 31, 'F' + '2' * 31, '45C11FA478E745FEA08D781CEA190FE5'
AVAILABLE = {
    'attributes': [
        {'name': 'City', 'id': 'A' + '1' * 31, 'forms': [
            {'id': LAT, 'name': 'Latitude', 'baseFormCategory': 'Latitude', 'formGeoRole': 5},
            {'id': LNG, 'name': 'Longitude', 'baseFormCategory': 'Longitude', 'formGeoRole': 6},
            {'id': ID, 'name': 'ID', 'baseFormCategory': 'ID', 'formGeoRole': 1}]},
        {'name': 'Region', 'id': 'A' + '2' * 31, 'forms': [{'id': ID, 'name': 'ID', 'dataType': 'UTF8Char'}]},
        {'name': 'Category', 'id': 'A' + '3' * 31, 'forms': [{'id': ID, 'name': 'ID', 'dataType': 'UTF8Char'}]},
        {'name': 'Order Date', 'id': 'A' + '4' * 31, 'forms': [{'id': 'D' * 32, 'name': 'ID', 'dataType': 'date'}]}],
    'metrics': [{'name': 'Sales Amount', 'id': 'M' + '1' * 31}, {'name': 'Profit Ratio', 'id': 'M' + '2' * 31}]}
SPEC = {
    'name': 'Map and filters', 'dataset': {'id': 'DS', 'name': 'Superstore'},
    'filters': [
        {'attribute': 'Region', 'style': 'drop_down', 'cascade_to': ['Category']},
        {'attribute': 'Category'},
        {'attribute': 'Order Date', 'style': 'slider'},
        {'attribute': 'Order Date', 'name': 'Since', 'date': {'after': '1/1/2025'}},
        {'metric': 'Profit Ratio', 'condition': {'op': 'between', 'value': [-0.5, 0.5]}}],
    'pages': [{'id': 'p', 'items': [
        {'id': 'kpi', 'type': 'iconic_kpi', 'metric': 'Sales Amount', 'box': [1, 1, 30, 10]},
        {'id': 'map', 'type': 'map', 'geo': 'City', 'color_by': 'Profit Ratio', 'size_by': 'Sales Amount',
         'layer_name': 'Cities', 'zoom': 3.3, 'center': [-96.5, 38.5], 'title_bar': False,
         'bands': [{'color': '#F39437', 'ceil': 0}, {'color': '#4F82B8', 'flr': 0}], 'box': [1, 12, 98, 80]}]}]}


class Checks(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(check_structure(SPEC), [])
        self.assertEqual(check_data(SPEC, Names(AVAILABLE)), [])

    def test_problems(self):
        bad = copy.deepcopy(SPEC)
        m = bad['pages'][0]['items'][1]
        m.update(data_points='marker', center=[38.5, -96.5, 1], zoom=30, bands=[{'color': 'orange'}], legend='yes')
        bad['filters'] += [{'attribute': 'Region'}, {'attribute': 'City', 'metric': 'Sales Amount'},
                           {'metric': 'Sales Amount', 'style': 'drop_down', 'condition': {'op': '~'}},
                           {'attribute': 'City', 'cascade_to': ['Nowhere']},
                           {'attribute': 'Category', 'date': {'before': 'x'}}]
        p = '\n'.join(check_structure(bad))
        for want in ('data_points must be one of bubble, area', 'center must be [longitude, latitude]',
                     'zoom must be a number', 'bands must be', 'legend must be true or false', "'Region' has more than one element filter",
                     'exactly one of "attribute" or "metric"', 'must be "slider" or "qualification"', 'condition op must be',
                     "cascade_to 'Nowhere'", 'date must be'):
            self.assertIn(want, p)

    def test_area_needs_boundary(self):
        bad = copy.deepcopy(SPEC)
        bad['pages'][0]['items'][1]['data_points'] = 'area'
        self.assertTrue(any('needs a "boundary"' in x for x in check_structure(bad)))

    def test_bubbles_need_lat_long(self):
        bad = copy.deepcopy(SPEC)
        bad['pages'][0]['items'][1]['geo'] = 'Region'
        self.assertTrue(any('no Latitude and Longitude forms' in x for x in check_data(bad, Names(AVAILABLE))))


class Build(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = FakeConn()
        cls.conn.api = cls._api(cls.conn.api)
        Builder(cls.conn, copy.deepcopy(SPEC), log=lambda *_: None).run(verify=False)
        cls.acts = acts(cls.conn)

    @staticmethod
    def _api(orig):
        def api(method, path, body=None):
            if path.startswith('/v2/cubes/'):
                return {'definition': {'availableObjects': AVAILABLE}}
            return orig(method, path, body)
        return api

    def test_map_zones_forms_and_props(self):
        zones = [u for a in self.acts if a.get('act') == 'updateTemplate' for u in a['actions']
                 if u.get('act') == 'addDropZoneUnit' and u['zoneId'] in (12, 17, 18, 7, 8, 9)]
        got = {(u['zoneId'], u['unitId'], u['unitType']) for u in zones}
        self.assertLessEqual({(12, 'A' + '1' * 31, 12), (17, LAT, 21), (18, LNG, 21), (7, 'M' + '2' * 31, 4),
                              (8, 'M' + '1' * 31, 4), (9, 'M' + '1' * 31, 4)}, got)
        forms = [u['attFormId'] for a in self.acts if a.get('act') == 'updateTemplate' for u in a['actions']
                 if u.get('act') == 'addForm']
        self.assertEqual(forms, [LAT, LNG])
        props = next(a['format']['FormattingWidget']['WidgetProps'] for a in self.acts if a.get('act') == 'format'
                     and 'Mapbox' in a.get('format', {}).get('FormattingWidget', {}).get('ClassName', '')
                     and 'gtp' in a['format']['FormattingWidget']['WidgetProps'])
        for want in ('<gtp value="2">', f'<lat value="{LAT}">', '<ln value="Cities">', '<mz value="3.3">'):
            self.assertIn(want, props)
        th = [u for a in self.acts if a.get('act') == 'updateTemplate' for u in a['actions'] if u.get('act') == 'threshold']
        self.assertEqual(th[0]['thresholdType'], 7)

    def test_filters_in_panel_order_with_cascade_last(self):
        ctl = [a for a in self.acts if a.get('act') == 'addControl']
        self.assertEqual([a['unitType'] for a in ctl], [12, 12, 12, 12, 4])
        # Category (the cascade target) is added before Region, which narrows it.
        names = [a['format']['FormattingAppearance']['Name'] for a in self.acts
                 if a.get('act') == 'format' and a.get('unitType') == 111 and 'FormattingAppearance' in a['format']]
        self.assertLess(names.index('Category'), names.index('Region'))
        region_node = ctl[names.index('Region')]['nodeKey']
        cascade = next(a for a in self.acts if a.get('act') == 'addControlTarget')
        self.assertTrue(cascade['keyContext'].startswith('1\u001e' + region_node))
        self.assertEqual(cascade['tgtKey'], ctl[names.index('Category')]['nodeKey'])
        styles = {a['format']['FormattingAppearance']['Name']: a['format']['FormattingSelector']['Style'] for a in self.acts
                  if a.get('act') == 'format' and a.get('unitType') == 111 and 'FormattingSelector' in a['format']}
        self.assertEqual(styles, {'Region': 0, 'Category': 9, 'Order Date': 1, 'Since': 11, 'Profit Ratio': 7})
        exprs = [a for a in self.acts if a.get('act') == 'setSelectorExpression']
        self.assertEqual([(e['expFunction'], e.get('expConstants')) for e in exprs],
                         [(8, '1/1/2025'), (17, '-0.5\u001e0.5')])
        self.assertEqual(exprs[0]['fid'], 'D' * 32)

    def test_filter_keys_unique(self):
        keys = [k for a in self.acts if a.get('act') == 'addControl' for k in (a['nodeKey'], a['ctlKey'])]
        self.assertEqual(len(keys), len(set(keys)))


if __name__ == '__main__':
    unittest.main()
