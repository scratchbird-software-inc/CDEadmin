##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The graph diagram types whose elements are drawn in the shape of their role (BPMN, UML, C4, SysML, Petri nets, ladder logic and so on).

``rendering-shapes.md`` gives the shape of every role and says a graph type draws an element with it; ``rendering-layout.md`` section 10 gives the layout (layered
unless the type or the view says otherwise). The standard has no reference drawing for these types, and does not state the size of an element that has none: the
sizes below are Studio's (72 high and 248 wide as in the tree types, whose reference drawings do exist). A type that
needs more than shapes and lines registers a module in :data:`MODULES`."""

from __future__ import annotations

import importlib
import json
import threading
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import card as card_module
from . import fonts, roles, shapes

TABLE = Path(__file__).resolve().parent / 'resources' / 'standard' / 'diagram-types.json'
# Graph types drawn as native cards, or by a module of their own in ``scene``.
ELSEWHERE = frozenset(('sbn@1', 'erd.crowfoot@1', 'concept.map@1', 'mindmap.basic@1', 'network.rack@1', 'event.model@1', 'railroad.syntax@1',
                       'org.tree@1', 'wbs.tree@1', 'family.tree@1', 'fault.tree@1', 'event.tree@1'))
INK = '#1f2933'
# Types that draw more than the shape of a role (markers, compartments, bands, adornments at the ends of a line). The module may define any of:
#   plan(elements, relations, appearance, view, document, diagnostics) -> appearance  places, sizes and line routes by record id, where the author gave none
#   size(record, spec, view) -> (width, height) | None       the box of an element without a size of its own
#   element(record, spec, x, y, w, h, view) -> item | None    the element; None leaves it to the shape of its role
#   finish(nodes, relations, document, view) -> [item]        what is drawn on top: ``nodes`` are the placed elements (``edges.Node``), ``relations`` the drawn records
MODULES: dict[str, str] = {
    'bpmn.basic@1': 'graph_bpmn', 'bpmn.choreography@1': 'graph_bpmn', 'bpmn.conversation@1': 'graph_bpmn', 'bpmn.process@1': 'graph_bpmn',
    'cmmn.basic@1': 'graph_case', 'cmmn.complete@1': 'graph_case', 'dmn.drd@1': 'graph_case',
    'fbd.basic@1': 'graph_control', 'ladder.basic@1': 'graph_control',
    'archimate.basic@1': 'graph_model', 'idef0.basic@1': 'graph_model', 'network.basic@1': 'graph_model', 'orm.basic@1': 'graph_model',
    'pert.cpm@1': 'graph_model', 'petri.basic@1': 'graph_model', 'requirements.basic@1': 'graph_model', 'vsm.basic@1': 'graph_model',
    'agent.flow@1': 'graph_process', 'dfd.gane_sarson@1': 'graph_process', 'dfd.yourdon@1': 'graph_process', 'epc.basic@1': 'graph_process',
    'epc.complete@1': 'graph_process', 'flow.basic@1': 'graph_process', 'flow.documented@2': 'graph_process', 'flow.iso5807@1': 'graph_process',
    'sdl.basic@1': 'graph_process', 'sdl.process@1': 'graph_process',
    'c4.component@1': 'graph_c4', 'c4.container@1': 'graph_c4', 'c4.context@1': 'graph_c4',
    'c4.deployment@1': 'graph_uml', 'c4.dynamic@1': 'graph_uml', 'soaml.services@1': 'graph_uml', 'state.composite@1': 'graph_uml',
    'state.flat@1': 'graph_uml', 'sysml.activity@1': 'graph_uml', 'sysml.statemachine@1': 'graph_uml', 'sysml.usecase@1': 'graph_uml',
    'uml.activity@1': 'graph_uml', 'uml.activity@2': 'graph_uml', 'uml.communication@1': 'graph_uml', 'uml.communication@2': 'graph_uml',
    'uml.composite@1': 'graph_uml', 'uml.deployment@1': 'graph_uml', 'uml.interaction_overview@1': 'graph_uml',
    'uml.interaction_overview@2': 'graph_uml', 'uml.object@1': 'graph_uml', 'uml.object@2': 'graph_uml', 'uml.profile@1': 'graph_uml',
    'uml.statemachine@1': 'graph_uml', 'uml.structure@1': 'graph_uml', 'uml.structure@2': 'graph_uml', 'uml.usecase@1': 'graph_uml',
    'uml.usecase@2': 'graph_uml', 'uml.usecase@3': 'graph_uml',
    'sysml.bdd@1': 'graph_sysml', 'sysml.bdd@2': 'graph_sysml', 'sysml.ibd@1': 'graph_sysml', 'sysml.ibd@2': 'graph_sysml',
    'sysml.package@1': 'graph_sysml', 'sysml.parametric@1': 'graph_sysml', 'sysml.parametric@2': 'graph_sysml',
    'sysml.requirements@1': 'graph_sysml',
    'uaf.actualresources@1': 'graph_uaf', 'uaf.dictionary@1': 'graph_uaf', 'uaf.operational@1': 'graph_uaf', 'uaf.personnel@1': 'graph_uaf',
    'uaf.projects@1': 'graph_uaf', 'uaf.resources@1': 'graph_uaf', 'uaf.security@1': 'graph_uaf', 'uaf.services@1': 'graph_uaf',
    'uaf.standards@1': 'graph_uaf', 'uaf.strategic@1': 'graph_uaf', 'uaf.summary@1': 'graph_uaf', 'uaf.systems@1': 'graph_uaf',
}
_lock = threading.Lock()
_types: dict[str, dict[str, Any]] = {}


def types() -> Mapping[str, Mapping[str, Any]]:
    """Every diagram type of the notation: ``label``, ``projection``, ``method``, ``kind``, ``elements``, ``relations``, ``defaults``."""
    with _lock:
        if not _types:
            _types.update(json.loads(TABLE.read_text(encoding='utf-8')))
        return _types


def is_shaped(profile: str) -> bool:
    from .scene import PROCESS_MODULES                                          # a type with a module draws its own notes as native cards
    return profile not in ELSEWHERE and profile not in PROCESS_MODULES and types().get(profile, {}).get('projection') == 'graph'


def module(profile: str) -> Any:
    name = MODULES.get(profile)
    return importlib.import_module('.' + name, __package__) if name else None


def default(profile: str, name: str) -> Any:
    return types().get(profile, {}).get('defaults', {}).get(name)


def _silhouette(role: str) -> str:
    row = roles.element_role(role, None) or {}
    return str(row.get('silhouette') or row.get('shape') or 'card')


def is_marker(role: str) -> bool:
    """A role whose shape has no room for a name inside (an event, a state's start, a fork bar): the name goes under it."""
    return _silhouette(role) in ROUND or _silhouette(role) == 'forkbar' or role == 'flow.forkjoin'


ROUND = frozenset(('circle', 'junction', 'initial', 'final', 'flowfinal', 'history', 'entrypoint', 'exitpoint', 'terminate', 'intermediate', 'parallelmode', 'userevent',
                   'hourglass', 'offpage'))
SMALL = frozenset(('diamond', 'choice', 'acceptpent', 'sendpent', 'delay', 'display', 'manualinput', 'manualop', 'triangleup', 'triangledown', 'xellipse', 'barellipse',
                   'parallelogram', 'cylinder', 'store', 'tag', 'burst', 'clippedcorner'))


def size(role: str, lines: int = 1) -> tuple[float, float]:
    """The box of an element whose size the author did not give."""
    kind = _silhouette(role)
    if kind in ROUND:
        return 48.0, 48.0
    if is_marker(role):
        return 120.0, 24.0
    if kind == 'actor':
        return 150.0, 110.0
    if kind in SMALL:
        return 180.0, 90.0 + max(0, lines - 2) * 18.0
    return 248.0, 72.0 + max(0, lines - 2) * 18.0


def wrap(text: str, width: float, px: float = 15) -> list[str]:
    """The text in lines no wider than ``width``, broken at spaces; a longer word stays whole."""
    out: list[str] = []
    for word in text.split():
        if out and fonts.text_width(out[-1] + ' ' + word, 'sans', px, 600) <= width:
            out[-1] += ' ' + word
        else:
            out.append(word)
    return out


def element(target: str, role: str, spec: Any, x: float, y: float, w: float, h: float, extra: Sequence[str] = ()) -> dict[str, Any] | None:
    """The element in its role's shape with its name, or None when the role has no shape of its own (the caller then draws the card)."""
    try:
        usual = (roles.element_role(role, None) or {}).get('fill')                      # a marker is filled with its line colour, unless the author chose a fill
        prims = shapes.draw(role, w, h, fill=None if spec.fill == usual else spec.fill, stroke=spec.border or spec.symbol)
    except shapes.ShapeUnsupported:
        return None
    label = next((p for p in prims if p['kind'] == 'text' and not any(run['text'] for run in p['runs'])), None)
    prims = [p for p in prims if p is not label]
    under = is_marker(role)
    run = (label or {}).get('runs', [{}])[0]
    style = {'font-size': 15, 'fill': spec.text_colour or INK, 'text-anchor': 'middle', 'font-weight': 600, **spec.text_style}
    px = float(style['font-size'])
    actor = _silhouette(role) == 'actor'
    lines = wrap(spec.title, 160.0 if under else w - 24 if not actor else 200.0, px)
    step = px * 1.2
    left = not under and run.get('style', {}).get('text-anchor') == 'start' or (not under and label is not None and 'text-anchor' not in run.get('style', {}) and float(run['x']) < w / 2)
    at = float(run['x']) if left else w / 2
    if left:
        style.pop('text-anchor')
    base = h + step if under else h - 3 if actor else (float(run['y']) if left else h / 2 + px / 3) - (len(lines) - 1) * step / 2
    for n, line in enumerate(lines):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': at, 'y': base + n * step, 'fontKey': spec.font, 'style': dict(style)}]})
    for n, line in enumerate(extra):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': w / 2, 'y': (base + (len(lines) + n) * step - 2), 'fontKey': 'sans',
                                                'style': {'font-size': 11, 'fill': '#475569', 'text-anchor': 'middle'}}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
                  'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'sbn-design-status': spec.status}})
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
