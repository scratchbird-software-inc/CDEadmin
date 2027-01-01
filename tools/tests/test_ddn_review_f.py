"""The review-dependent structural rules of semantic.ts (completeProfileDiagnostics) in review_rules.py: draft and review severity of each rule."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402


def element(i, role, extra=''):
    return 'element "%s" as "%s"\n    with\n        id "%s"\n        title "%s"\n%s\n' % (i, role, i, i, extra)


def relation(i, role, a, b, extra=''):
    return ('relation "%s" as "%s"\n    with\n        id "%s"\n%s        endpoints\n            item\n                definition\n                    id "%s"\n'
            '            item\n                definition\n                    id "%s"\n\n') % (i, role, i, extra, a, b)


def view(profile, ids):
    items = ''.join('                item\n                    id "%s"\n' % i for i in ids)
    return 'view "view" as "%s"\n    with\n        id "view"\n        title "t"\n        selection\n            include\n%s        background\n            color "#ffffff"\n' % (profile, items)


def doc(profile, elements, relations=()):
    ids = [e[0] for e in elements] + [r[0] for r in relations]
    text = 'version sbnd_v1.00\n\n' + ''.join(element(*e) for e in elements) + ''.join(relation(*r) for r in relations)
    return text + view(profile, ids)


def found(text, review):
    return {(d['code'], d['severity']) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-')}


class ReviewRules(unittest.TestCase):
    def both(self, text, code, draft, review):
        d, r = found(text, False), found(text, True)
        self.assertEqual(next((s for c, s in d if c == code), None), draft, (code, 'draft', d))
        self.assertEqual(next((s for c, s in r if c == code), None), review, (code, 'review', r))

    def test_tree_root_review_only(self):
        t = doc('org.tree@1', [('a', 'role'), ('b', 'role')])
        self.both(t, 'SBN-TREE-ROOT', None, 'error')
        t = doc('org.tree@1', [('a', 'role'), ('b', 'role')], [('r', 'reports_to', 'a', 'b')])
        self.both(t, 'SBN-TREE-ROOT', None, None)

    def test_tree_parent_and_cycle_always(self):
        t = doc('wbs.tree@1', [('a', 'role'), ('b', 'role'), ('c', 'role')], [('r1', 'x', 'a', 'c'), ('r2', 'x', 'b', 'c')])
        self.both(t, 'SBN-TREE-PARENT', 'error', 'error')
        t = doc('wbs.tree@1', [('a', 'role'), ('b', 'role')], [('r1', 'x', 'a', 'b'), ('r2', 'x', 'b', 'a')])
        self.both(t, 'SBN-TREE-CYCLE', 'error', 'error')

    def test_conformance_org_tree_is_clean(self):
        t = open(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance') + '/sbn/148-tree-org.sbnd').read()
        self.assertEqual(found(t, True), set())

    def test_flow_rules(self):
        base = [('s', 'flow.start'), ('d', 'flow.decision'), ('x', 'flow.process'), ('e', 'flow.end')]
        rel = [('r1', 'flow.next', 's', 'd'), ('r2', 'flow.next', 'd', 'x'), ('r3', 'flow.next', 'x', 'e')]
        t = doc('flow.process@1', base, rel)
        self.both(t, 'SBN-FLOW-BRANCH', None, 'error')
        self.both(doc('flow.process@1', [('x', 'flow.process')]), 'SBN-FLOW-TERMINALS', None, 'error')
        t = doc('flow.process@1', [('s', 'flow.start'), ('e', 'flow.end'), ('o', 'flow.process')], [('r1', 'flow.next', 's', 'e')])
        self.both(t, 'SBN-FLOW-REACHABILITY', None, 'error')
        t = doc('flow.process@1', [('s', 'flow.start'), ('m', 'flow.merge'), ('e', 'flow.end')], [('r1', 'flow.next', 's', 'm'), ('r2', 'flow.next', 'm', 'e')])
        self.both(t, 'SBN-ACTIVITY-MERGE', None, 'error')
        t = doc('flow.process@1', [('s', 'flow.start'), ('f', 'flow.forkjoin'), ('e', 'flow.end')], [('r1', 'flow.next', 's', 'f'), ('r2', 'flow.next', 'f', 'e')])
        self.both(t, 'SBN-ACTIVITY-FAN', None, 'error')
        t = doc('flow.process@1', [('s', 'flow.start'), ('e', 'flow.end')], [('r1', 'flow.next', 'e', 's')])
        self.both(t, 'SBN-FLOW-START', 'error', 'error')
        self.both(t, 'SBN-FLOW-END', 'error', 'error')

    def test_flow_metrics_is_not_checked(self):
        self.assertEqual({c for c, _ in found(doc('flow.metrics@1', [('x', 'flow.process')]), True)} & {'SBN-FLOW-TERMINALS'}, set())

    def test_dfd(self):
        t = doc('dfd.basic@1', [('p', 'dfd.process'), ('q', 'dfd.process'), ('s', 'dfd.store'), ('t', 'dfd.store')], [('r', 'dfd.flow', 's', 't')])
        self.both(t, 'SBN-DFD-BYPASS', 'error', 'error')
        self.both(t, 'SBN-PROFILE-INCOMPLETE', None, 'warning')
        n = 'metadata\n            x_diagram\n                number "1"\n'
        t = doc('dfd.basic@1', [('p', 'dfd.process', '        ' + n), ('q', 'dfd.process', '        ' + n)])
        self.both(t, 'SBN-DFD-NUMBER', 'error', 'error')

    def test_requirements(self):
        t = doc('requirements.basic@1', [('a', 'requirement')])
        self.both(t, 'SBN-PROFILE-INCOMPLETE', None, 'warning')
        n = '        metadata\n            x_diagram\n                code "R1"\n                text "t"\n'
        t = doc('requirements.basic@1', [('a', 'requirement', n), ('b', 'requirement', n)])
        self.both(t, 'SBN-REQUIREMENT-CODE', 'error', 'error')
        self.assertNotIn(('SBN-PROFILE-INCOMPLETE', 'warning'), found(t, True))

    def test_usecase_subjects(self):
        t = doc('uml.usecase@2', [('a', 'uml.usecase'), ('b', 'uml.usecase')], [('r', 'uml.include', 'a', 'b')])
        self.both(t, 'SBN-PROFILE-INCOMPLETE', None, 'warning')

    def test_chen(self):
        weak = '        metadata\n            x_chen\n                weak true\n'
        t = doc('chen.binary@2', [('e', 'entity', weak)])
        self.both(t, 'SBN-CHEN-OWNER', 'error', 'error')
        self.both(t, 'SBN-PROFILE-INCOMPLETE', None, 'warning')
        t = doc('chen.binary@2', [('e', 'entity'), ('f', 'entity')], [('r', 'assoc', 'e', 'f')])
        self.both(t, 'SBN-PROFILE-INCOMPLETE', None, 'warning')
        self.assertNotIn(('SBN-PROFILE-INCOMPLETE', 'warning'), found(doc('chen.basic@1', [('e', 'entity'), ('f', 'entity')], [('r', 'assoc', 'e', 'f')]), True))
        t = doc('chen.basic@1', [('e', 'entity'), ('f', 'entity')], [('r', 'assoc', 'e', 'f', '        metadata\n            x_nary\n                ends\n                    item\n                        element "f"\n')])
        self.both(t, 'SBN-CHEN-NARY', 'error', 'error')

    def test_crowfoot(self):
        t = doc('erd.crowfoot@1', [('e', 'entity'), ('f', 'entity')], [('r', 'rel', 'e', 'f')])
        self.both(t, 'SBN-PROFILE-INCOMPLETE', None, 'warning')

    def test_composition_and_generalization(self):
        t = doc('sbn@1', [('a', 'cls'), ('b', 'cls')], [('r1', 'generalization', 'a', 'b'), ('r2', 'generalization', 'b', 'a')])
        self.both(t, 'SBN-GENERALIZATION-CYCLE', 'error', 'error')


if __name__ == '__main__':
    unittest.main()
