##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""Process, case, decision, control and model types: what the scope of each type promises is on the drawing (``graph_process``, ``graph_bpmn``, ``graph_case``,
``graph_control``, ``graph_model``)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import graph_model, scene  # noqa: E402

STARTERS = ROOT / 'web/pgadmin/cdeadmin/ddn_render/starters'
TYPES = ('agent.flow@1', 'archimate.basic@1', 'bpmn.basic@1', 'bpmn.choreography@1', 'bpmn.conversation@1', 'bpmn.process@1', 'chen.binary@2', 'cmmn.basic@1',
         'cmmn.complete@1', 'decision.rules@1', 'dfd.gane_sarson@1', 'dfd.yourdon@1', 'dmn.drd@1', 'epc.basic@1', 'epc.complete@1', 'fbd.basic@1',
         'flow.basic@1', 'flow.documented@2', 'flow.iso5807@1', 'idef0.basic@1', 'ladder.basic@1', 'network.basic@1', 'orm.basic@1', 'pert.cpm@1',
         'petri.basic@1', 'requirements.basic@1', 'sdl.basic@1', 'sdl.process@1', 'vsm.basic@1')


def starter(name):
    return scene.build_scene((STARTERS / (name + '.sbnd')).read_text(encoding='utf-8'))


def document(profile, elements, relations=()):
    """A small text: elements are (id, role, lines of metadata), relations (id, role, from, to)."""
    out = ['version sbnd_v1.00', '']
    for name, role, metadata in elements:
        out += ['element "%s" as "%s"' % (name, role), '    with', '        id "%s"' % name, '        title "%s"' % name.upper(),
                *(['        metadata', *('            ' + line for line in metadata)] if metadata else []), '']
    for name, role, a, b in relations:
        out += ['relation "%s" as "%s"' % (name, role), '    endpoint "%s"' % a, '    endpoint "%s"' % b, '    with', '        id "%s"' % name, '']
    out += ['view "v" as "%s"' % profile, '    with', '        id "v"', '        title "V"']
    if elements:
        out += ['        selection', '            include']
        out += [line for record in (*elements, *relations) for line in ('                item', '                    id "%s"' % record[0])]
    return scene.build_scene('\n'.join(out) + '\n')


def items(found, target):
    return [i for i in found['items'] if i.get('target') == target]


def texts(found, target=None):
    return [run['text'] for i in found['items'] if target in (None, i.get('target')) for p in i['primitives'] if p['kind'] == 'text' for run in p['runs']]


def kinds(found, target):
    return [p['kind'] for i in items(found, target) for p in i['primitives']]


def box(found, target):
    return items(found, target)[0]['bounds']


def codes(found):
    return sorted(d['code'] for d in found['diagnostics'] if d.get('severity') in ('error', 'warning'))


class StarterTests(unittest.TestCase):

    def test_every_type_has_a_starter_that_draws_without_findings(self):
        for name in TYPES:
            with self.subTest(name):
                found = starter(name)
                self.assertEqual(codes(found), [])
                self.assertNotIn('relation-end-not-drawn', [d['code'] for d in found['diagnostics']])

    def test_an_empty_view_is_drawn(self):
        for name in TYPES:
            if name not in ('decision.rules@1',):                                # a decision table needs its columns and says so
                with self.subTest(name):
                    self.assertNotIn('error', [d.get('severity') for d in document(name, [])['diagnostics']])


class ProcessTests(unittest.TestCase):

    def test_agent_steps_stand_in_columns_and_tools_under_their_agent(self):
        found = starter('agent.flow@1')
        left = [box(found, i)['x'] for i in ('s', 'a', 'w', 'h', 'ok', 'e')]
        self.assertEqual(left, sorted(left))
        for agent, called in (('a', 'mem'), ('w', 't'), ('w', 'm')):
            above, below = box(found, agent), box(found, called)
            self.assertAlmostEqual(above['x'] + above['width'] / 2, below['x'] + below['width'] / 2)
            self.assertGreater(below['y'], above['y'] + above['height'])

    def test_agent_findings(self):
        found = document('agent.flow@1', [('s', 'agent.start', ()), ('t', 'agent.start', ()), ('d', 'flow.decision', ()), ('e', 'agent.end', ())],
                         [('r', 'agent.flow', 's', 'd')])
        self.assertEqual(codes(found), ['SBN-AGENT-DECISION', 'SBN-AGENT-END', 'SBN-AGENT-START'])

    def test_data_flow_process_is_round_for_one_method_and_boxed_for_the_other(self):
        self.assertIn('ellipse', [p['kind'] for p in items(starter('dfd.yourdon@1'), 'p1')[0]['primitives'] if p.get('bounds', {}).get('width', 0) > 50])
        found = starter('dfd.gane_sarson@1')
        self.assertTrue({'1', 'Take the order', 'Sales desk'} <= set(texts(found, 'p1')))

    def test_channel_names_its_signals_and_gates(self):
        found = starter('sdl.basic@1')
        self.assertIn('C2 [go] NODELAY', texts(found, 'r2'))
        self.assertIn('user gate', texts(found))

    def test_epc_connector_shows_its_operator(self):
        self.assertIn('XOR', texts(starter('epc.basic@1'), 'x'))


class BpmnTests(unittest.TestCase):

    def test_boundary_event_stands_on_the_edge_of_its_activity(self):
        found = starter('bpmn.process@1')
        host, event = box(found, 'fix'), box(found, 'late')
        self.assertAlmostEqual(event['y'] + event['height'] / 2, host['y'] + host['height'])

    def test_choreography_bands_name_both_participants(self):
        self.assertTrue({'Shop', 'Customer', 'Propose a date'} <= set(texts(starter('bpmn.choreography@1'), 'ask')))

    def test_every_trigger_has_its_own_mark(self):
        triggers = ('message', 'timer', 'signal', 'error', 'escalation', 'compensation', 'conditional', 'link', 'terminate', 'cancel',
                    'multiple', 'parallel_multiple')
        found = document('bpmn.process@1', [(t, 'flow.start', ('x_event', '    type "%s"' % t)) for t in triggers])
        marks = {str([p for p in items(found, t)[0]['primitives'] if p['kind'] != 'text']) for t in triggers}
        self.assertEqual(len(marks), len(triggers))


class CaseTests(unittest.TestCase):

    def test_sentry_is_on_the_edge_of_what_it_guards(self):
        found = starter('cmmn.complete@1')
        for sentry, host, side in (('in', 'ask', 0), ('late', 'look', 1)):
            at, by = box(found, sentry), box(found, host)
            self.assertAlmostEqual(at['x'] + at['width'] / 2, by['x'] + by['width'] * side)

    def test_case_plan_frames_its_items(self):
        found = starter('cmmn.complete@1')
        frame = max((i['bounds'] for i in items(found, 'plan')), key=lambda b: b['width'])
        for i in ('ask', 'look', 'choose', 'file', 'timer', 'solved'):
            b = box(found, i)
            self.assertTrue(frame['x'] <= b['x'] and b['x'] + b['width'] <= frame['x'] + frame['width'] and frame['y'] <= b['y']
                            and b['y'] + b['height'] <= frame['y'] + frame['height'])

    def test_boxed_expression_is_shown(self):
        self.assertIn('score 70 or more', texts(starter('dmn.drd@1'), 'risk'))


class ControlTests(unittest.TestCase):

    def test_ladder_has_rails_numbered_rungs_and_coils_at_the_right(self):
        found = starter('ladder.basic@1')
        coils = {box(found, i)['x'] + box(found, i)['width'] for i in ('motor', 'alarm', 'clear')}
        self.assertEqual(len(coils), 1)
        self.assertTrue({'1', '2', '3'} <= set(texts(found, 'view')))
        self.assertEqual(box(found, 'start')['y'], box(found, 'motor')['y'])
        self.assertGreater(box(found, 'hold')['y'], box(found, 'start')['y'])

    def test_wires_end_at_their_pins(self):
        found = starter('fbd.basic@1')
        self.assertTrue({'IN1 : BOOL', 'OUT : BOOL'} <= set(texts(found, 'and')))
        self.assertIn('ellipse', kinds(found, 'and'))                            # the negated input


class ModelTests(unittest.TestCase):

    def test_schedule(self):
        days = {'a': 3, 'b': 10, 'c': 4, 'd': 2}
        links = [('a', 'b'), ('a', 'c'), ('b', 'd'), ('c', 'd')]
        found = graph_model.schedule(days, links)
        self.assertEqual(found['c'], (3, 7, 9, 13, 6))
        self.assertEqual([i for i in days if found[i][4] == 0], ['a', 'b', 'd'])
        self.assertIsNone(graph_model.schedule(days, [*links, ('d', 'a')]))

    def test_pert_findings(self):
        estimate = ('x_estimate 2',)
        self.assertEqual(codes(document('pert.cpm@1', [('a', 'analysis.task', ())])), ['SBN-PJ125'])
        self.assertEqual(codes(document('pert.cpm@1', [('a', 'analysis.task', estimate), ('b', 'analysis.task', estimate)],
                                        [('r', 'analysis.precedes', 'a', 'b'), ('q', 'analysis.precedes', 'b', 'a')])), ['SBN-PJ124'])

    def test_idef0_arrows_use_the_side_of_their_port(self):
        found = starter('idef0.basic@1')
        self.assertIn('A2', texts(found, 'a2'))
        activity = box(found, 'a1')
        self.assertLess(items(found, 'a1.c')[0]['bounds']['y'], activity['y'])   # a control comes from above
        self.assertGreater(items(found, 'a1.m')[0]['bounds']['y'] + items(found, 'a1.m')[0]['bounds']['height'], activity['y'] + activity['height'])
        self.assertLess(items(found, 'a1.i')[0]['bounds']['x'], activity['x'])

    def test_petri_tokens_and_weights(self):
        found = starter('petri.basic@1')
        dots = [p for p in items(found, 'wait')[0]['primitives'] if p['kind'] == 'ellipse' and p['bounds']['width'] < 10]
        self.assertGreaterEqual(len(dots), 3)
        self.assertIn('2', texts(found, 'r5'))
        self.assertNotIn('1', texts(found, 'r1'))

    def test_orm_fact_has_one_box_for_each_role(self):
        found = starter('orm.basic@1')
        self.assertEqual(box(found, 'works')['width'], 2 * graph_model.ROLE_W)
        self.assertTrue(any('{A, B, C}' == t for t in texts(found, 'g')))

    def test_value_stream_times_are_added_up(self):
        self.assertTrue({'Waiting: 180 min', 'Work: 12 min'} <= set(texts(starter('vsm.basic@1'), 'view')))

    def test_layers_business_above_application_above_technology(self):
        found = document('archimate.basic@1', [('t', 'archi.technology_node', ()), ('a', 'archi.application_component', ()),
                                                ('b', 'archi.business_process', ())],
                         [('r', 'archi.rel', 't', 'a'), ('q', 'archi.rel', 'a', 'b')])
        self.assertLess(box(found, 'b')['y'], box(found, 'a')['y'])
        self.assertLess(box(found, 'a')['y'], box(found, 't')['y'])

    def test_devices_stand_along_the_bus(self):
        found = starter('network.basic@1')
        line = box(found, 'lan')
        for device in ('sw', 'file', 'r', 'db', 'sw2'):
            middle = box(found, device)['x'] + box(found, device)['width'] / 2
            self.assertTrue(line['x'] <= middle <= line['x'] + line['width'])


if __name__ == '__main__':
    unittest.main()
