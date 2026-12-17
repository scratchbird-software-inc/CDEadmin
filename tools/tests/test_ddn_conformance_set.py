"""The whole DDN conformance set against the server-side renderer (numbers within 0.02).

Cases listed in KNOWN_DIFFERENT are findings reported to the DDN owner (docs: ddn-change-requests/RENDERING_FINDINGS_AND_DATA_NEEDS.md); every other case
must match, so a change that breaks one fails here, and a fix to a known case makes the second test ask for its removal from the list.
"""
import collections
import glob
import json
import os
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402
from pgadmin.cdeadmin.ddn_render.card import absolute  # noqa: E402

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance'))
TOLERANCE = 0.02
# Cases 383 and 010 matched after the 2026-12-16 refresh (DDN revision 0e72a0af0) and left the list, as did 397, 398, 404, 426, 443 and 477 below.
KNOWN_DIFFERENT = {'006', '055', '076', '131', '147', '153', '157', '158', '160', '176', '177'}
# DDN inserted the twelve extruded-chart cases 387 to 398 on 2026-12-13 and numbered every later case 12 higher; the numbers below follow the new numbering.
# Open renderer work, not yet reported as differences in the geometry: DDN specified the matrices (RACI, CRUD, relationships, heatmap, strategy
# matrices, story map), the maps (outlines, symbols, choropleths) and one more timeline case on 2026-12-11 and 12; the server-side renderer does not
# implement them yet (docs/ALPHA400_FINDINGS.md, finding 119). Each case leaves this list when it matches (the second test asks for it).
NOT_YET_IMPLEMENTED = {
    '399', '400', '401', '402', '403', '405', '406', '407', '408',
    '411', '412', '413', '414', '415', '417', '418', '419', '420',
    '421', '422', '423', '424', '425', '428', '429', '430', '432',
    '433', '434', '437', '465', '466', '467', '468', '469', '470',
    '471', '472', '473', '474', '475', '476', '478', '479', '480',
    '481', '482', '483', '484', '485', '486', '487', '488', '490',
    '491', '492', '493', '496', '497', '498', '499',
}
# Extruded charts (`iso: true`, `depth`), rendering-chart-extruded.md, added by DDN on 2026-12-13: not yet drawn by the server-side renderer.
EXTRUDED_CHARTS = {
    '387', '388', '389', '390', '391', '392', '393', '394', '395', '396',
}
# The grid settings of DDN (2026-12-11 to 13; rendering-grid.md): matrices, record tables, panels, canvases, timelines and maps are sized by `projection.options.grid`
# (auto sizing is the default), with headers, stripes, merging, borders and the dark-theme fills. Open port work for the profiles the host already draws.
GRID_SETTINGS = {
    '409', '410', '416', '438', '439', '440', '441', '446', '447', '448', '449', '450',
    '451', '452', '453', '454', '455', '456', '457', '458', '459', '460', '461', '462',
    '463', '464', '489', '500', '501', '502', '503', '504', '505', '506', '507', '510',
    '511', '512', '513', '514', '515', '516', '518', '527', '528', '529', '530', '531',
    '532', '533', '534', '535', '536', '537', '538', '539', '540', '541', '542', '543',
    '544', '545', '546', '547', '548', '549', '550', '551', '552', '553', '554', '555',
    '556', '557', '558', '559', '560', '561', '562', '563', '564', '565', '566', '567',
    '568', '569', '570', '571', '572', '573', '574', '575', '576', '577', '578', '579',
    '580', '581', '582', '583', '584', '585', '586', '587', '588', '589', '590', '591',
    '592', '593', '594', '595', '596', '597', '612', '613', '625', '626', '627', '628',
    '629', '630',
}
# Diagram types DDN added from 2026-12-12 (gantt chart, Kanban, flow metrics, resource load, lineage, incident timeline, SIPOC, PDCA, DMAIC, 8D, five whys, A3,
# force field, interrelationship, PDPC, backlog, daily board, review, retrospective, definition of done, burndown). No ScratchRobin designer draws them yet
# (Project Manager and Design & Planning have no specification); the host refuses such a view rather than draw it wrongly.
NEW_PROFILES = {
    '598', '599', '600', '601', '602', '603', '604', '605', '606', '607', '608', '609',
    '610', '611', '614', '615', '616', '617', '618', '619', '620', '621', '622', '623',
    '624', '631', '632', '633', '634', '635', '636', '637', '638', '639', '640', '641',
    '642', '643', '644', '645', '646', '647', '648', '649', '650', '651', '652', '653',
    '654', '655', '656', '657', '658', '659', '660', '661', '662', '663', '664', '665',
    '666', '667', '668', '669', '670', '671', '672', '673', '674', '675', '676', '677',
    '678', '679', '680', '681', '682', '683', '684', '685', '686', '687', '688', '689',
    '690', '691', '692', '693', '694', '695', '696', '697', '698', '699', '700', '701',
    '702', '703', '704', '705', '706', '707', '708', '709', '710', '711', '712', '713',
    '714', '715', '716', '717', '718', '719', '720', '721', '722', '723', '724', '725',
    '726', '727', '728', '729', '730', '731', '732', '733', '734', '735', '736', '737',
    '738', '739', '740', '741', '742', '743', '744', '745', '746', '747', '748', '749',
    '750', '751', '752', '753', '754', '755', '756', '757', '758', '759', '760', '761',
    '762', '763', '764', '765', '766', '767', '768', '769', '770', '771', '772', '773',
    '774', '775', '776', '777', '778', '779', '780', '781', '782', '783', '784', '785',
    '786', '787', '788', '789', '790', '791', '792', '793', '794', '795', '796', '797',
    '798', '799', '800', '801', '802', '803', '804', '805', '806', '807', '808', '809',
    '810', '811', '812', '813', '814', '815', '816', '817', '818', '819', '820', '821',
    '822', '823', '824', '825', '826', '827', '828', '829', '830', '831', '832', '833',
    '834', '835', '836', '837', '838', '839', '840', '841', '842', '843', '844', '845',
    '846', '847', '848', '849', '850', '851', '852', '853', '854', '855', '856', '857',
    '858', '859', '860', '861', '862', '863', '864', '865', '866', '867', '868', '869',
    '870', '871', '872', '873', '874', '875', '876', '877', '878', '879', '880', '881',
    '882', '883', '884', '885', '886', '887', '888', '889', '890', '891', '892', '893',
    '894', '895', '896', '897', '898', '899', '900', '901', '902', '903', '904', '905',
    '906', '907', '908', '909', '910', '911', '912', '913', '914', '915', '916', '917',
    '918', '919', '920', '921', '922', '923', '924', '925', '926', '927', '928', '929',
    '930', '931',
}
KNOWN_DIFFERENT = KNOWN_DIFFERENT | NOT_YET_IMPLEMENTED | EXTRUDED_CHARTS | GRID_SETTINGS | NEW_PROFILES


def close(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= TOLERANCE
    if isinstance(a, str) and isinstance(b, str) and re.search(r'\d', a):
        ta, tb = re.findall(r'-?\d+\.?\d*|[A-Za-z]', a), re.findall(r'-?\d+\.?\d*|[A-Za-z]', b)
        return len(ta) == len(tb) and all(x == y or (re.match(r'-?\d', x) and re.match(r'-?\d', y) and abs(float(x) - float(y)) <= TOLERANCE) for x, y in zip(ta, tb))
    return a == b


def norm(v):
    if isinstance(v, float):
        return round(v, 3)
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items() if k not in ('id', 'fontKey')}
    if isinstance(v, list):
        return [norm(x) for x in v]
    return v


def keyed(items):
    counts, out = collections.Counter(), {}
    for item in items:
        key = (item['target'], item['layer'], counts[(item['target'], item['layer'])])
        counts[(item['target'], item['layer'])] += 1
        out[key] = item
    return out


def verdict(name):
    reference = json.load(open(CONFORMANCE / 'scenes' / (name + '.scene.json')))['items']
    mine = keyed(scene.build_scene(open(CONFORMANCE / 'ddn' / (name + '.ddn')).read())['items'])
    wanted = keyed(reference)
    if any(k not in mine for k in wanted):
        return 'count'
    return 'ok' if all(close(norm(absolute(a)['primitives']), norm(absolute(mine[k])['primitives'])) for k, a in wanted.items()) else 'diff'


@unittest.skipUnless(CONFORMANCE.is_dir(), 'the DDN conformance set is not checked out')
class ConformanceSet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {os.path.basename(f)[:-4]: verdict(os.path.basename(f)[:-4]) for f in sorted(glob.glob(str(CONFORMANCE / 'ddn' / '*.ddn')))}

    def test_every_case_outside_the_known_findings_matches(self):
        failing = sorted(n for n, v in self.results.items() if v != 'ok' and n[:3] not in KNOWN_DIFFERENT)
        self.assertEqual(failing, [])

    def test_a_known_finding_that_now_matches_leaves_the_list(self):
        fixed = sorted(n for n, v in self.results.items() if v == 'ok' and n[:3] in KNOWN_DIFFERENT)
        self.assertEqual(fixed, [], 'remove these from KNOWN_DIFFERENT')


if __name__ == '__main__':
    unittest.main()
