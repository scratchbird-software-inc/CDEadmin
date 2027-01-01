##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The structural and graph-profile rules of a view that depend on the review flag (``completeProfileDiagnostics`` in ``packages/profiles/src/semantic.ts``).

Code and severity follow the reference; the message text is ScratchBird Studio's. ``incomplete(...)`` in the reference is a warning (``SBN-PROFILE-INCOMPLETE``) that is only
emitted when the document is in review; the rules written ``review &&`` there are emitted as errors in a review only. Everything else is an error in a draft too.

Covered: org.tree/wbs.tree, family.tree, the flow and activity profiles (``flow.*`` but not ``flow.metrics``, ``uml.activity``, ``sysml.activity``), ``dfd.*``, the use-case
profiles, requirements, ``chen.*`` and ``chebotko.conceptual@1``, ``chebotko.logical@1``, ``erd.crowfoot@1`` and the association, composition and generalization relation rules.
Not covered (no data the host tracks, or no host drawing): see the report that came with this module (ports, UML package/template/genset rules, SDL, ORM, CMMN, DMN, ladder,
region validation of views, interface compatibility).
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import parse

_TREE = ('org.tree@1', 'wbs.tree@1')
_FLOW_LINKS = ('flow.next', 'flow.continues', 'uml.flow')


def _obj(v: Any) -> Mapping[str, Any]:
    return v if isinstance(v, Mapping) else {}


def _arr(v: Any) -> list[Any]:
    if isinstance(v, list):
        return v
    if isinstance(v, Mapping) and isinstance(v.get('items'), list):
        return v['items']
    return []


def _text(v: Any) -> str:
    return v if isinstance(v, str) else ''


def _finite(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _path(v: Any, *keys: str) -> Any:
    for k in keys:
        v = v.get(k) if isinstance(v, Mapping) else None
    return v


def _ref(v: Any) -> str:
    """The id a reference names: a string, ``{id}`` or ``{definition: {id}}``."""
    if isinstance(v, str):
        return v
    if isinstance(v, Mapping):
        return _text(v.get('id')) or _text(_path(v, 'definition', 'id'))
    return ''


class _Link:
    __slots__ = ('item', 'src', 'dst', 'ends')

    def __init__(self, item: parse.Record, src: parse.Record, dst: parse.Record, ends: list[Mapping[str, Any]]) -> None:
        self.item, self.src, self.dst, self.ends = item, src, dst, ends


def diagnostics(view: parse.Record, document: Mapping[str, Any], review: bool) -> list[dict[str, Any]]:
    """The review-dependent structural diagnostics of ``view``; ``review`` is True when the document is in review."""
    profile = _text(view.props.get('profile')) or view.role
    records: list[parse.Record] = document['records']
    by_id = {r.id: r for r in records if r.kind in ('element', 'relation')}
    selected_ids = [_ref(i) for i in _arr(_path(view.props, 'selection', 'include'))]
    chosen = {i for i in selected_ids if i in by_id}
    pool = [by_id[i] for i in selected_ids if i in by_id] if chosen else list(by_id.values())
    nodes = [r for r in pool if r.kind == 'element']
    edges = [r for r in pool if r.kind == 'relation']
    keys = {r.id for r in pool}
    out: list[dict[str, Any]] = []

    def issue(code: str, message: str, target: str = view.id, severity: str = 'error') -> None:
        out.append({'code': code, 'severity': severity, 'message': message, 'target': target})

    def incomplete(message: str, target: str = view.id) -> None:
        if review:
            issue('SBN-PROFILE-INCOMPLETE', message, target, 'warning')

    def meta(r: parse.Record, name: str) -> Any:
        return _obj(r.props.get('metadata')).get(name)

    links: list[_Link] = []
    for e in edges:
        ends = [x for x in _arr(e.props.get('endpoints')) if isinstance(x, Mapping)]
        a, b = by_id.get(_ref(_path(ends[0], 'definition')) if len(ends) > 0 else ''), by_id.get(_ref(_path(ends[1], 'definition')) if len(ends) > 1 else '')
        if a is None or b is None:
            a, b = (by_id.get(e.endpoints[0]) if len(e.endpoints) > 0 else None), (by_id.get(e.endpoints[1]) if len(e.endpoints) > 1 else None)
        if a is not None and b is not None:
            links.append(_Link(e, a, b, ends))

    def incoming(n: parse.Record, within: Sequence[_Link] = links) -> list[_Link]:
        return [l for l in within if l.dst.id == n.id]

    def outgoing(n: parse.Record, within: Sequence[_Link] = links) -> list[_Link]:
        return [l for l in within if l.src.id == n.id]

    def members(n: parse.Record) -> list[parse.Record]:
        return [m for m in (by_id.get(_ref(x)) for x in _arr(n.props.get('members'))) if m is not None]

    def selected_ref(reference: Any, roles: Sequence[str] | None = None) -> parse.Record | None:
        t = by_id.get(_ref(reference))
        return t if t is not None and t.id in keys and (roles is None or t.role in roles) else None

    def unique(values: Sequence[str], code: str, description: str) -> None:
        defined = [v for v in values if v]
        if len(set(defined)) != len(defined):
            issue(code, description)

    def acyclic(subset: Sequence[_Link]) -> bool:
        """The reference's ``topological`` over all selected nodes."""
        ids = {n.id for n in nodes}
        degree = {i: 0 for i in ids}
        outs: dict[str, list[str]] = {i: [] for i in ids}
        for l in subset:
            if l.src.id in ids and l.dst.id in ids:
                degree[l.dst.id] += 1
                outs[l.src.id].append(l.dst.id)
        queue = [i for i, d in degree.items() if not d]
        for i in queue:
            for nxt in outs[i]:
                degree[nxt] -= 1
                if not degree[nxt]:
                    queue.append(nxt)
        return len(queue) == len(nodes)

    def cycle(subset: Sequence[_Link], code: str) -> None:
        if not acyclic(subset):
            issue(code, 'The declared relationship graph must be acyclic')

    if profile in _TREE:
        if review and nodes and len([n for n in nodes if not incoming(n)]) != 1:
            issue('SBN-TREE-ROOT', 'Exactly one decomposition root is required')
        if any(len(incoming(n)) > 1 for n in nodes):
            issue('SBN-TREE-PARENT', 'A child cannot have multiple parents')
        cycle(links, 'SBN-TREE-CYCLE')

    if profile == 'family.tree@1':
        parents = [l for l in links if re.search('parent', l.item.role)]
        cycle(parents, 'SBN-FAMILY-CYCLE')
        for n in nodes:
            if len(incoming(n, parents)) > 2:
                issue('SBN-FAMILY-PARENTS', 'At most two parents are supported', n.id)

    if re.match(r'^(flow\.(?!metrics@)|uml\.activity|sysml\.activity)', profile):
        flow = [l for l in links if l.item.role in _FLOW_LINKS]
        active = [n for n in nodes if not re.search('annotation|note|data|lane|group', n.role)]
        starts = [n for n in active if re.search(r'(?:^|\.)start$|initial$', n.role)]
        ends_ = [n for n in active if re.search(r'(?:^|\.)end$|final$|terminate$', n.role)]
        if review and active and (not starts or not ends_):
            issue('SBN-FLOW-TERMINALS', 'Completed flow requires a start and an end')
        for n in starts:
            if incoming(n, flow):
                issue('SBN-FLOW-START', 'Start cannot have incoming control flow', n.id)
        for n in ends_:
            if outgoing(n, flow):
                issue('SBN-FLOW-END', 'End cannot have outgoing control flow', n.id)
        for n in active:
            ins, outs = incoming(n, flow), outgoing(n, flow)
            if re.search('decision$', n.role) and review:
                labels = [_text(_path(l.item.props, 'metadata', 'x_diagram', 'branch')) or _text(l.item.props.get('title')) for l in outs]
                if len(outs) < 2 or any(not s.strip() for s in labels) or len(set(labels)) != len(labels):
                    issue('SBN-FLOW-BRANCH', 'Decisions require at least two distinct nonempty branch labels', n.id)
            if re.search('forkjoin$', n.role) and review and not (len(ins) == 1 and len(outs) >= 2 or len(ins) >= 2 and len(outs) == 1):
                issue('SBN-ACTIVITY-FAN', 'Fork/join requires a valid split or join fan', n.id)
            if re.search('merge$', n.role) and review and (len(ins) < 2 or len(outs) != 1):
                issue('SBN-ACTIVITY-MERGE', 'Merge requires at least two incoming and exactly one outgoing flow', n.id)
            if (re.search('fork$', n.role) and review and (len(ins) != 1 or len(outs) < 2)) or (re.search('(?<!fork)join$', n.role) and review and (len(ins) < 2 or len(outs) != 1)):
                issue('SBN-ACTIVITY-FAN', 'Fork and join fan counts are invalid', n.id)

        def reachable(origins: Sequence[parse.Record], reverse: bool) -> set[str]:
            visited = {o.id for o in origins}
            queue = list(origins)
            for q in queue:
                for l in (incoming(q, flow) if reverse else outgoing(q, flow)):
                    nxt = l.src if reverse else l.dst
                    if nxt.id not in visited:
                        visited.add(nxt.id)
                        queue.append(nxt)
            return visited

        if review and starts and ends_:
            frm, to = reachable(starts, False), reachable(ends_, True)
            for n in active:
                if n.id not in frm or n.id not in to:
                    issue('SBN-FLOW-REACHABILITY', 'Every control node must be reachable from a start and able to reach an end', n.id)
        groups: dict[str, list[parse.Record]] = {}
        for n in nodes:
            if meta(n, 'x_continuation') is not None:
                groups.setdefault(_text(_obj(meta(n, 'x_continuation')).get('key')), []).append(n)
        for gid, pair in groups.items():
            source = next((n for n in pair if _obj(meta(n, 'x_continuation')).get('side') == 'out'), None)
            target = next((n for n in pair if _obj(meta(n, 'x_continuation')).get('side') == 'in'), None)
            if review and (len(pair) != 2 or source is None or target is None
                           or not any(l.item.role == 'flow.continues' and l.src is source and l.dst is target for l in flow)):
                issue('SBN-FLOW-CONTINUATION', 'Continuation %s requires one outgoing and one incoming connector joined by flow.continues' % gid)
        lanes = {x for n in nodes if re.search('lane$', n.role) for x in (n.id, _text(n.props.get('name')))}
        for region in _arr(view.props.get('regions')):
            lanes.update((_text(_obj(region).get('id')), _text(_obj(region).get('name'))))
        for n in nodes:
            if meta(n, 'x_partition') is not None and _text(_obj(meta(n, 'x_partition')).get('lane')) not in lanes:
                issue('SBN-ACTIVITY-PARTITION', 'Partition must name a declared lane', n.id)

    if profile.startswith('dfd.'):
        processes = [n for n in nodes if n.role == 'dfd.process']
        number = lambda n: _text(_path(n.props, 'metadata', 'x_diagram', 'number'))  # noqa: E731
        unique([number(n) for n in processes], 'SBN-DFD-NUMBER', 'Process numbers must be unique')
        for n in processes:
            if review and (not number(n) or not incoming(n) or not outgoing(n)):
                incomplete('Completed process needs a number and incoming/outgoing data flow', n.id)
        for l in links:
            if l.src.role != 'dfd.process' and l.dst.role != 'dfd.process':
                issue('SBN-DFD-BYPASS', 'A data flow requires a process at one end', l.item.id)

    composition: list[_Link] = []
    for l in links:
        sm, tm = _path(l.item.props, 'qualifiers', 'source', 'mark'), _path(l.item.props, 'qualifiers', 'target', 'mark')
        if sm in ('diamond', 'filled-diamond') and tm in ('diamond', 'filled-diamond'):
            issue('SBN-ASSOCIATION-AGGREGATION', 'Aggregation/composition may be declared at only one association end', l.item.id)
        if sm == 'filled-diamond' or l.item.role == 'sysml.composition':
            composition.append(l)
        elif tm == 'filled-diamond':
            composition.append(_Link(l.item, l.dst, l.src, l.ends))
        for side in ('source', 'target'):
            card = _obj(_path(l.item.props, 'qualifiers', side, 'cardinality'))
            if _finite(card.get('min')) and _finite(card.get('max')) and card['min'] > card['max']:
                issue('SBN-CARDINALITY-ORDER', 'Cardinality minimum cannot exceed maximum', l.item.id)
    if composition:
        cycle(composition, 'SBN-COMPOSITION-CYCLE')
        for n in nodes:
            if len(incoming(n, composition)) > 1:
                issue('SBN-COMPOSITION-OWNER', 'A composed part cannot have multiple composite owners', n.id)
    generalizations = [l for l in links if re.search(r'generaliz|\.extends$', l.item.role)]
    if generalizations:
        cycle(generalizations, 'SBN-GENERALIZATION-CYCLE')
        for l in generalizations:
            if l.src.role != l.dst.role:
                issue('SBN-GENERALIZATION-KIND', 'Generalization endpoints must have the same classifier kind', l.item.id)

    if 'usecase' in profile:
        cycle([l for l in links if re.search('include|generaliz', l.item.role)], 'SBN-USECASE-CYCLE')
        if not profile.endswith('@1') or profile.startswith('sysml.'):
            for l in [l for l in links if re.search('include|extend', l.item.role)]:
                def subjects(n: parse.Record) -> list[parse.Record]:
                    return [s for s in (by_id.get(_ref(x)) for x in _arr(_obj(meta(n, 'x_usecase')).get('subjects'))) if s is not None]
                a, b = subjects(l.src), subjects(l.dst)
                if review and (not a or not b):
                    incomplete('Use cases require declared subjects', l.item.id)
                elif a and not any(s in b for s in a):
                    issue('SBN-USECASE-SUBJECT', 'Include and extend endpoints must share a subject', l.item.id)
                if 'extend' in l.item.role:
                    detail = _obj(meta(l.item, 'x_usecase'))
                    if detail.get('condition') is not None and detail.get('condition_ref') is not None:
                        issue('SBN-USECASE-CONDITION', 'Extend cannot have conflicting condition forms', l.item.id)
                    points = _arr(_obj(meta(l.dst, 'x_usecase')).get('extension_points'))
                    if _text(detail.get('extension_point')) not in points:
                        issue('SBN-USECASE-EXTENSION', 'Extend must target a declared extension point', l.item.id)

    if profile in ('requirements.basic@1', 'sysml.requirements@1'):
        reqs = [n for n in nodes if n.role.endswith('requirement')]
        code = lambda n: _text(_path(n.props, 'metadata', 'x_diagram', 'code'))  # noqa: E731
        unique([code(n) for n in reqs], 'SBN-REQUIREMENT-CODE', 'Requirement codes must be unique')
        for n in reqs:
            if review and (not code(n).strip() or not _text(_path(n.props, 'metadata', 'x_diagram', 'text')).strip()):
                incomplete('A completed requirement needs nonempty code and text', n.id)

    if profile.startswith('chen.') or profile == 'chebotko.conceptual@1':
        owner_links: list[_Link] = []
        for l in links:
            if any(e.get('member') is not None for e in l.ends):
                issue('SBN-CHEN-MEMBER', 'Chen relationships connect entities, not member endpoints', l.item.id)
            extras = _arr(_obj(meta(l.item, 'x_nary')).get('ends'))
            if extras and profile != 'chen.nary@3':
                issue('SBN-CHEN-NARY', 'N-ary associations require chen.nary@3', l.item.id)
            if extras:
                parts = [l.src, l.dst] + [selected_ref(_obj(v).get('element'), ['entity']) for v in extras]
                if l.item.role != 'assoc' or any(p is None for p in parts) or len({p.id for p in parts if p is not None}) != len(parts):
                    issue('SBN-CHEN-NARY-ENDS', 'N-ary assoc ends must be distinct selected entities', l.item.id)
            if profile != 'chen.basic@1' and review:
                for side in ('from', 'to'):
                    card = _obj(_obj(meta(l.item, 'x_chen')).get(side))
                    if card.get('min') is None or card.get('max') is None:
                        incomplete('Chen participant ends require explicit min/max bounds', l.item.id)
        for n in nodes:
            chen = _obj(meta(n, 'x_chen'))
            for f in members(n):
                c = _obj(meta(f, 'x_chen'))
                if (c.get('key') or c.get('partial_key')) and (c.get('derived') or c.get('multivalued')):
                    issue('SBN-CHEN-KEY', 'A key cannot be derived or multivalued', f.id)
            if chen.get('weak'):
                owner = selected_ref(chen.get('owner'), ['entity'])
                if owner is None or owner is n:
                    issue('SBN-CHEN-OWNER', 'Weak entity requires a different selected entity owner', n.id)
                else:
                    owner_links.append(_Link(n, owner, n, []))
                identifying = [l for l in links if _obj(meta(l.item, 'x_chen')).get('identifying') and n.id in (l.src.id, l.dst.id)]
                if review and (not any(_obj(meta(f, 'x_chen')).get('partial_key') for f in members(n)) or len(identifying) != 1):
                    incomplete('Weak entity requires a partial key and exactly one identifying relation', n.id)
        cycle(owner_links, 'SBN-CHEN-OWNER-CYCLE')

    if profile == 'chebotko.logical@1':
        for n in [n for n in nodes if n.role == 'table']:
            cols = members(n)
            prop = lambda c: _obj(c.props.get('properties'))  # noqa: E731
            partition = [c for c in cols if prop(c).get('key') == 'partition']
            clustering = [c for c in cols if prop(c).get('key') == 'clustering']
            if not partition:
                incomplete('A Chebotko table needs at least one partition-key column', n.id)
            queries = _obj(meta(n, 'x_chebotko')).get('queries')
            if not any(_text(q).strip() for q in (_arr(queries) or [queries])):
                incomplete('A Chebotko table names the queries it serves (x_chebotko.queries)', n.id)
            for c in partition + clustering:
                if prop(c).get('nullable') is True:
                    issue('SBN-CHEBOTKO-KEY-NULLABLE', 'Key columns cannot be nullable', c.id)
                if _obj(meta(c, 'x_member')).get('static') is True:
                    issue('SBN-CHEBOTKO-KEY-STATIC', 'A key column cannot be static', c.id)
                if _text(prop(c).get('shape')) in ('set', 'array', 'map'):
                    issue('SBN-CHEBOTKO-KEY-COLLECTION', 'A key column cannot be a collection', c.id)
            for c in cols:
                if prop(c).get('sort') is not None and prop(c).get('key') != 'clustering':
                    issue('SBN-CHEBOTKO-SORT', 'Sort direction applies to clustering columns only', c.id)
                if _obj(meta(c, 'x_member')).get('static') is True and not clustering:
                    issue('SBN-CHEBOTKO-STATIC', 'Static columns require the table to have a clustering column', c.id)

    if profile == 'erd.crowfoot@1':
        for l in links:
            labels = _obj(meta(l.item, 'x_endlabels'))
            for side in ('source', 'target'):
                card = _obj(_obj(meta(l.item, 'x_chen')).get('from' if side == 'source' else 'to'))
                mn, mx = card.get('min'), card.get('max')
                derived = ('one' if mn == 1 and mx == 1 else 'zeroone' if mn == 0 and mx == 1 else 'many' if mn == 1 and mx == 'many'
                           else 'zeromany' if mn == 0 and mx == 'many' else None)
                mark = _path(l.item.props, 'properties', 'source_mark' if side == 'source' else 'target_mark')
                if mark is None:
                    mark = _obj(labels.get(side)).get('multiplicity')
                if mark is None:
                    mark = derived
                if mark is None:
                    incomplete('Crows-foot connections require both endpoint marks', l.item.id)
                elif str(mark) not in ('one', 'zeroone', 'many', 'zeromany'):
                    issue('SBN-CROWFOOT-MARK', 'Unknown crows-foot endpoint mark', l.item.id)
    return out


def apply(scene: dict[str, Any], text: str, review: bool) -> None:
    """Append the review rules of the scene's view to its diagnostics."""
    document = parse.read_document(text)
    view = next((r for r in document['records'] if r.kind == 'view' and r.id == scene.get('view')), None)
    if view is not None:
        scene.setdefault('diagnostics', []).extend(diagnostics(view, document, review))
