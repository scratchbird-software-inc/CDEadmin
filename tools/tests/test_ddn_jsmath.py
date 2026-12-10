"""``ddn_render.jsmath`` reproduces V8's ``Math`` functions bit for bit (the vectors were produced by Node 22 / V8 12.4; each is an argument for which the C library's
result differs in the last bit, plus one where it agrees). The path text of the DDN reference is written with full digits, so the last bit shows."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import datascene, jsmath  # noqa: E402

VECTORS = {
    'sin': [(-4.198943775950764, '0.8710574610710232'), (-3.9663076319054067, '0.7343543489635416'), (-4.868128519797579, '0.987897090435754'),
            (-1.3443069507886714, '-0.9744607367653247')],
    'cos': [(19.588134027869756, '0.7394265776081996'), (79.08040064878921, '-0.8574081206527722'), (-8.821747501525152, '-0.8236207017180439'),
            (67.27085255377912, '-0.269996598149209')],
    'tan': [(-0.4372696652881607, '-0.46744933033411257'), (-1.1039066920684006, '-1.9838942454847017'), (1.2350994555692458, '2.866129167450763')],
    'asin': [(0.6278280670769516, '0.6787596356386789'), (-0.8604826262528489, '-1.0362162082887512'), (-0.9945903593879573, '-1.4667336050465')],
    'log': [(19.43792206363436, '2.967225903588436'), (50.54420894690404, '3.922848378011774'), (1.7146476929873145, '0.5392076326853676')],
    'exp': [(-2.4723097993041794, '0.08438971041689394'), (8.342405316167252, '4198.175546342734'), (1.9355271722868412, '6.927695181818921')],
    'atan': [(-3.656319234336033, '-1.3038260304791907'), (-4.733688236880251, '-1.362605540120684'), (1.1637568906075524, '0.860935905124945')],
}


class JsMath(unittest.TestCase):
    def test_functions_match_v8(self):
        for name, cases in VECTORS.items():
            for argument, expected in cases:
                self.assertEqual(datascene.js_number(getattr(jsmath, name)(argument)), expected, '%s(%r)' % (name, argument))

    def test_special_values(self):
        self.assertTrue(math.isnan(jsmath.sin(math.inf)))
        self.assertEqual(jsmath.log(0.0), -math.inf)
        self.assertTrue(math.isnan(jsmath.log(-1.0)))
        self.assertEqual(jsmath.exp(710.0), math.inf)
        self.assertEqual(jsmath.exp(-746.0), 0.0)
        self.assertEqual(jsmath.atan2(1.0, 0.0), math.pi / 2)
        self.assertEqual(jsmath.hypot(3.0, 4.0), 5.0)
        self.assertEqual(jsmath.pow(2.0, 10.0), 1024.0)

    def test_path_numbers_are_written_in_full(self):
        self.assertEqual(datascene.points_path([(1 / 3, 2.0), (0.1 + 0.2, -0.0)]), 'M0.3333333333333333,2L0.30000000000000004,0')


if __name__ == '__main__':
    unittest.main()
