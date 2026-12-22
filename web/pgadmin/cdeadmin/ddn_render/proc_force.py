##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Force-field diagrams, ``force.field@1`` (``rendering-force-field.md``, ``forceField`` in ``graph-profiles.ts``): a centre box naming the change, a panel of driving forces
at its left and of restraining forces at its right, and one horizontal arrow from each force into the centre box whose line weight comes from a table of five."""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit

SIDES = ('driving', 'restraining')
COLOURS = {'driving': ('#f0fdf4', '#16a34a', '#15803d'), 'restraining': ('#fef2f2', '#dc2626', '#b91c1c')}
HEADINGS = {'driving': 'Driving forces', 'restraining': 'Restraining forces'}
WEIGHTS = {1: 1.5, 2: 2.5, 3: 4.0, 4: 5.5, 5: 7.0}
PW, GAP, CW, PAD, HEAD, FGAP, MIN_FORCE = 280.0, 80.0, 200.0, 10.0, 54.0, 12.0, 44.0
FW = PW - 2 * PAD
LINE, SMALL, BADGE_H, EPAD, MIN_H = 17.0, 14.0, 16.0, 10.0, 120.0
LIMIT, CLIMIT = FW - 2 * EPAD, CW - 2 * PAD
LINE_COLOUR = '#94a3b8'


class _Force:
    def __init__(self, record: parse.Record) -> None:
        setting = kit.section(record.props, 'x_force')
        score = setting.get('score')
        valid = isinstance(score, (int, float)) and not isinstance(score, bool) and float(score).is_integer() and 1 <= int(score) <= 5
        self.record = record
        self.score = int(score) if valid else None
        self.title = kit.title_of(record)
        self.note = kit.text_of(setting.get('note'))
        self.evidence = kit.text_of(setting.get('evidence'))
        self.title_lines = kit.wrap(self.title, LIMIT, 13)
        self.note_lines = kit.wrap(self.note, LIMIT, 11) if self.note else []
        self.evidence_lines = kit.wrap('Evidence: ' + self.evidence, LIMIT, 11) if self.evidence else []
        self.badge = kit.estimate('%d/5' % self.score, 10) + 10 if self.score is not None else 0.0
        c = EPAD + (BADGE_H + 4 if self.score is not None else 0.0) + LINE * len(self.title_lines)
        c += 4 + SMALL * len(self.note_lines) if self.note_lines else 0.0
        c += 4 + SMALL * len(self.evidence_lines) if self.evidence_lines else 0.0
        self.height = max(MIN_FORCE, c + EPAD)


def _count(n: int) -> str:
    return '%d %s' % (n, 'force' if n == 1 else 'forces')


def _issue(code: str, message: str, key: str | None, **flags: bool) -> dict[str, Any]:
    """``severity`` follows ``completeProfileDiagnostics``: DDN-FORCE-SIDE and -CHANGE are errors unless marked ``incomplete`` (a warning in a draft, an error in a
    review), DDN-FORCE-SCORE is always an error and the others are warnings."""
    always = (code in ('DDN-FORCE-SIDE', 'DDN-FORCE-CHANGE') and not flags.get('incomplete')) or code == 'DDN-FORCE-SCORE'
    out: dict[str, Any] = {'code': code, 'severity': 'error' if always else 'warning', 'message': message, 'target': key}
    if flags.get('incomplete'):
        out['incomplete'] = True
    return out


def _diagnose(view: parse.Record, entries: list[tuple[parse.Record, dict[str, Any]]], containers: list[parse.Record], diagnostics: list[dict[str, Any]]) -> None:
    """``computeForce`` (force.ts): the issues of the picture, in the order the reference finds them."""
    def clean(v: Any) -> str:
        return v.strip() if isinstance(v, str) else ''

    def given(v: Any) -> bool:
        return v is not None and not (isinstance(v, str) and v.strip() == '')

    by_id = {r.id: (r, x) for r, x in entries}
    issues: list[dict[str, Any]] = []
    built: dict[str, tuple[str, bool]] = {}                      # id -> (evidence, has a valid score)

    def build_force(ident: str) -> tuple[str, bool]:
        record, x = by_id[ident]
        score = x.get('score')
        valid = isinstance(score, (int, float)) and not isinstance(score, bool) and float(score).is_integer() and 1 <= score <= 5
        if given(score) and not valid:
            issues.append(_issue('DDN-FORCE-SCORE', '%s: the score must be a whole number from 1 to 5' % kit.title_of(record), ident))
        return clean(x.get('evidence')), valid

    placed_in: dict[str, str] = {}
    in_container: set[str] = set()
    claimed: dict[str, parse.Record] = {}
    held: dict[str, list[str]] = {s: [] for s in SIDES}
    for c in containers:
        written = clean(kit.section(c.props, 'x_force').get('side'))
        side = None
        if not written:
            issues.append(_issue('DDN-FORCE-SIDE', 'A side needs x_force.side: driving or restraining', c.id, incomplete=True))
        elif written not in SIDES:
            issues.append(_issue('DDN-FORCE-SIDE', '"%s" is not a side: use driving or restraining' % written, c.id))
        elif written in claimed:
            issues.append(_issue('DDN-FORCE-SIDE', 'Two containers are the %s side; their forces are drawn together on it' % written, c.id))
            side = written
        else:
            claimed[written] = c
            side = written
        for member in kit.member_ids(c):
            if member not in by_id:
                continue
            if member in in_container:
                issues.append(_issue('DDN-FORCE-SIDE', 'A force can be on only one side', c.id))
                continue
            in_container.add(member)
            built[member] = build_force(member)
            if side:
                held[side].append(member)
                placed_in[member] = side
    unplaced: list[str] = []
    for r, _x in entries:
        if r.id in placed_in:
            continue
        if r.id not in built:
            built[r.id] = build_force(r.id)
        unplaced.append(r.id)
        if r.id not in in_container:
            issues.append(_issue('DDN-FORCE-SIDE', 'This force is on no side; it is listed under the picture', r.id, incomplete=True))
    if not clean(kit.option(view, 'change')):
        issues.append(_issue('DDN-FORCE-CHANGE', 'The view has no change option: say which change is being considered', None, incomplete=True))
    for side in SIDES:
        ids = held[side]
        key = claimed[side].id if side in claimed else None
        if not ids:
            issues.append(_issue('DDN-FORCE-EMPTY', 'The %s side has no forces' % side, key))
        scored = sum(1 for i in ids if built[i][1])
        if 0 < scored < len(ids):
            issues.append(_issue('DDN-FORCE-MIXED', 'On the %s side some forces have a score and some do not: an unscored force looks weaker' % side, key))
    for ident in [i for s in SIDES for i in held[s]] + unplaced:
        if not built[ident][0]:
            issues.append(_issue('DDN-FORCE-EVIDENCE', 'The force "%s" has no evidence' % kit.title_of(by_id[ident][0]), ident))
    for issue in issues:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    containers = [r for r in elements if r.role == 'container']
    forces = {r.id: _Force(r) for r in objects}
    change_text, goal_text = kit.text_of(kit.option(view, 'change')), kit.text_of(kit.option(view, 'goal'))
    named = {c.id: kit.text_of(kit.section(c.props, 'x_force').get('side')) for c in containers}
    claimed: dict[str, parse.Record] = {}
    for c in containers:
        if named[c.id] in SIDES and named[c.id] not in claimed:
            claimed[named[c.id]] = c
    owner_of: dict[str, parse.Record] = {}
    for c in containers:
        for ident in kit.member_ids(c):
            if ident in forces and ident not in owner_of:
                owner_of[ident] = c
    placed: dict[str, list[_Force]] = {s: [] for s in SIDES}
    for c in containers:
        if named[c.id] in SIDES:
            for ident in kit.member_ids(c):
                if owner_of.get(ident) is c and forces[ident] not in placed[named[c.id]]:
                    placed[named[c.id]].append(forces[ident])
    placed_ids = {f.record.id for lst in placed.values() for f in lst}

    unplaced = [f for f in forces.values() if f.record.id not in placed_ids]
    _diagnose(view, [(r, kit.section(r.props, 'x_force')) for r in objects], containers, diagnostics)

    def need(side: str) -> float:
        lst = placed[side]
        return HEAD + (sum(f.height for f in lst) + FGAP * (len(lst) - 1) if lst else MIN_FORCE) + PAD

    left, top = 20.0, 64.0
    change_lines = kit.wrap(change_text or 'No change written', CLIMIT, 15)
    goal_lines = kit.wrap('Goal: ' + goal_text, CLIMIT, 12) if goal_text else []
    content_h = 20 + 20 * len(change_lines) + (8 + 15 * len(goal_lines) if goal_lines else 0)
    height = max(need('driving'), need('restraining'), content_h + 2 * PAD, MIN_H)
    cx = left + PW + GAP
    right_x = cx + CW + GAP
    bottom = top + height
    out: list[dict[str, Any]] = []
    arrows: list[dict[str, Any]] = []
    anchor = objects[0] if objects else containers[0] if containers else None
    if anchor is not None:
        y0 = top + (height - content_h) / 2
        mid = cx + CW / 2
        prims = [kit.rounded(cx, top, CW, height, '#ffffff', '#64748b', 10, 2.5), kit.label('Change being considered', mid, y0 + 11, 11, {'text-anchor': 'middle', 'opacity': 0.7})]
        for k, text in enumerate(change_lines):
            if text:
                prims.append(kit.label(text, mid, y0 + 20 + 15 + 20 * k, 15, {'text-anchor': 'middle', 'font-weight': 700, **({} if change_text else {'opacity': 0.6})}))
        gy = y0 + 20 + 20 * len(change_lines) + 8
        for k, text in enumerate(goal_lines):
            if text:
                prims.append(kit.label(text, mid, gy + 12 + 15 * k, 12, {'text-anchor': 'middle', 'font-weight': 600, 'opacity': 0.85}))
        out.append(kit.item('view', kit.bounds(cx, top, CW, height), prims))
    for side in SIDES:
        lst = placed[side]
        px = left if side == 'driving' else right_x
        pale, strong, arrow = COLOURS[side]
        prims = [kit.rounded(px, top, PW, height, pale, strong, 8, 1.5), kit.label(HEADINGS[side], px + PAD, top + PAD + 17, 15, {'font-weight': 600}),
                 kit.label(_count(len(lst)), px + PAD, top + PAD + 34, 12, {'opacity': 0.8})]
        panel = kit.bounds(px, top, PW, height)
        if side in claimed:
            out.append(kit.item(claimed[side].id, panel, prims))
        elif anchor is not None:
            out.append(kit.item('view', panel, prims))
        fy = top + HEAD
        if not lst and anchor is not None:
            out.append(kit.item('view', kit.bounds(px + PAD, fy, FW, MIN_FORCE),
                                [kit.rounded(px + PAD, fy, FW, MIN_FORCE, 'none', LINE_COLOUR, 4, 1, '4 3'),
                                 kit.label('None written', px + PW / 2, fy + 27, 12, {'text-anchor': 'middle', 'opacity': 0.7})]))
        for i, f in enumerate(lst):
            x0 = px + PAD + EPAD
            ps = [kit.box(px + PAD, fy, FW, f.height, '#ffffff', LINE_COLOUR, 1)]
            c = fy + EPAD
            if f.score is not None:
                ps += [kit.rounded(x0, c, f.badge, BADGE_H, pale, strong, 8, 1), kit.label('%d/5' % f.score, x0 + f.badge / 2, c + 12, 10, {'text-anchor': 'middle', 'font-weight': 700})]
                c += BADGE_H + 4
            ps += [kit.label(t, x0, c + 13 + LINE * k, 13) for k, t in enumerate(f.title_lines) if t]
            c += LINE * len(f.title_lines)
            if f.note_lines:
                ps += [kit.label(t, x0, c + 4 + 11 + SMALL * k, 11, {'opacity': 0.7}) for k, t in enumerate(f.note_lines)]
                c += 4 + SMALL * len(f.note_lines)
            if f.evidence_lines:
                ps += [kit.label(t, x0, c + 4 + 11 + SMALL * k, 11, {'font-weight': 600, 'opacity': 0.85}) for k, t in enumerate(f.evidence_lines)]
                c += 4 + SMALL * len(f.evidence_lines)
            out.append(kit.item(f.record.id, kit.bounds(px + PAD, fy, FW, f.height), ps))
            w = WEIGHTS[f.score or 1]
            hl, hh = 6 + 2 * w, 3 + w
            y = fy + f.height / 2
            direction = 1 if side == 'driving' else -1
            sx = px + PAD + FW if side == 'driving' else px + PAD
            ex = cx if side == 'driving' else cx + CW
            if anchor is not None:
                arrows.append(kit.item('view', kit.bounds(min(sx, ex), y - hh, abs(ex - sx), 2 * hh),
                                       [kit.line((sx, y), (ex - direction * hl, y), arrow, w), kit.polygon([(ex, y), (ex - direction * hl, y - hh), (ex - direction * hl, y + hh)], arrow, arrow, 1)]))
            fy += f.height + FGAP
    for i, f in enumerate(unplaced):
        y = bottom + 28 + i * 22
        text = f.title + ' (no side)'
        out.append(kit.item(f.record.id, kit.bounds(left, y - 14, kit.estimate(text, 13) + 22, 18), [kit.box(left, y - 10, 10, 10, 'none', LINE_COLOUR, 1.2), kit.label(text, left + 16, y, 13)]))
    claimed_ids = {c.id for c in claimed.values()}
    for i, c in enumerate(c for c in containers if c.id not in claimed_ids):
        name = named[c.id]
        y = bottom + 28 + (len(unplaced) + i) * 22
        text = kit.title_of(c) + (' (no side set)' if not name else ' (a second %s)' % name if name in SIDES else ' (not a side)')
        out.append(kit.item(c.id, kit.bounds(left, y - 14, kit.estimate(text, 13) + 22, 18), [kit.box(left, y - 10, 10, 10, 'none', '#dc2626', 1.2), kit.label(text, left + 16, y, 13)]))
    out += kit.note_items(view, document, left + 2 * PW + 2 * GAP + CW + 24, top)
    return out + arrows, None
