"""The check sheet (``check.sheet@1``, cases 1180 to 1200) against the DDN reference scenes (``rendering-check-sheet.md``, ``profiles/src/check.ts``, ``CHECK-RULES.md``):
the columns, counts, sums and diagnostics through ``proc_check.analyse`` and the arithmetic of a drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_check, scene as scene_module  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def row(key, counts=None, group=None, note=None, kind=None, title=None):
    return {'key': key, 'title': title or key, 'counts': counts, 'group': group, 'note': note, 'kind': kind}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_check_sheet_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'check.sheet@1']
        self.assertEqual(len(names), 21)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Counts(unittest.TestCase):
    def test_parts_are_read_at_the_last_colon(self):
        counts, bad = proc_check.parse_counts(' Mon : 3 , A:B:2, Tue:1.5, Wed:-1, :4, Thu, Fri:1e2, Sat:9007199254740992 ')
        self.assertEqual([(c['label'], c['value']) for c in counts], [('Mon', 3), ('A:B', 2), ('Fri', 100)])
        self.assertEqual(bad, ['Tue:1.5', 'Wed:-1', ':4', 'Thu', 'Sat:9007199254740992'])

    def test_columns_come_from_the_counts_in_order_of_first_appearance(self):
        r = proc_check.analyse([row('a', 'Mon:1, Tue:2'), row('b', ' MON : 3, Wed:1')])
        self.assertEqual(r['columns'], ['Mon', 'Tue', 'Wed'])
        self.assertEqual([x['cells'] for x in r['rows']], [[1, 2, None], [3, None, 1]])
        self.assertEqual((r['column_totals'], r['grand']), ([4, 2, 1], 7))

    def test_a_column_written_twice_in_a_row_is_added_and_noted(self):
        r = proc_check.analyse([row('a', 'Mon:1, mon:2')])
        self.assertEqual(r['rows'][0]['cells'], [3])
        self.assertEqual(found(r), [('SBN-CHECK-DUPLICATE', 'warning', 'a')])

    def test_zero_counts_make_a_zero_total_and_no_counts_make_none(self):
        r = proc_check.analyse([row('a', 'Mon:0'), row('b')])
        self.assertEqual((r['rows'][0]['total'], r['rows'][1]['total'], r['grand']), (0, None, 0))


class Checks(unittest.TestCase):
    def test_written_columns_repeat_and_off_sheet_counts(self):
        r = proc_check.analyse([row('a', 'Mon:1, Fri:2, x')], 'Mon, mon , Tue,')
        self.assertEqual(r['columns'], ['Mon', 'Tue'])
        self.assertEqual(r['repeated'], ['mon'])
        self.assertEqual(r['rows'][0]['off_sheet'], ['Fri:2'])
        self.assertEqual(r['rows'][0]['not_read'], ['x'])
        self.assertEqual(found(r), [('SBN-CHECK-COUNTS', 'error', 'a'), ('SBN-CHECK-COUNTS', 'error', 'a'), ('SBN-CHECK-DUPLICATE', 'warning', None)])

    def test_kind_duplicate_category_empty_and_missing_columns(self):
        r = proc_check.analyse([row('a', kind='tally'), row('b', title='a')])
        self.assertEqual(found(r), [('SBN-CHECK-COLUMNS', 'warning', None), ('SBN-CHECK-DUPLICATE', 'warning', 'b'), ('SBN-CHECK-KIND', 'error', 'a')])
        self.assertEqual(found(proc_check.analyse([], 'Mon')), [('SBN-CHECK-EMPTY', 'warning', None)])

    def test_caption(self):
        self.assertEqual(proc_check.caption(1, 1, 1), '1 category, 1 column, 1 observation')
        self.assertEqual(proc_check.caption(6, 5, 109), '6 categories, 5 columns, 109 observations')


class Tally(unittest.TestCase):
    def test_strokes_and_widths(self):
        self.assertEqual(len(proc_check.tally_strokes(7, 0, 0)), 7)
        self.assertEqual(proc_check.tally_strokes(5, 10, 0)[4], (7, 13, 31, 3))
        self.assertEqual([proc_check.tally_width(n) for n in (1, 4, 5, 6, 10, 20)], [0, 18, 21, 30, 51, 111])


class Drawing(unittest.TestCase):
    def test_the_full_sheet_arithmetic(self):
        text = ('version sbnd_v1.00\n\nelement "r" as "object"\n    with\n        id "r"\n        title "Label jam"\n        metadata\n            x_check\n'
                '                counts "Mon:1"\n\nview "v" as "check.sheet@1"\n    with\n        id "v"\n        projection\n            options\n                sheet "S"\n')
        items = scene_module.build_scene(text)['items']
        row_item = next(i for i in items if i['target'] == 'r')
        self.assertEqual(row_item['bounds'], {'x': 32, 'y': 64 + 8 + 20 + 8 + 16 + 30, 'width': 160 + 56 + 56, 'height': 32})
        caption = next(i for i in items if i['target'] == 'v' and i['bounds']['height'] == 28)
        self.assertEqual(caption['primitives'][1]['runs'][0]['text'], '1 category, 1 column, 1 observation')


if __name__ == '__main__':
    unittest.main()
