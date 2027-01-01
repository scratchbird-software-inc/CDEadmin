##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Run lineage record, ``runlin.record@1`` (``rendering-run-lineage.md``, the rules and checks in ``RUNLIN-RULES.md``).

The jobs of a record, a row for each run with the datasets it read at the left and those it wrote at the right, and the run events in a table, as the author
wrote them. A dataset is drawn once for each use, so no arrow crosses another. Nothing is run, captured or timed, and nothing says that the record is
complete."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from . import parse
from . import proc_record_common as r
from . import proc_register_common as g
from . import proc_shared_lii as s

STATES = {'running': '#2563eb', 'completed': '#16a34a', 'failed': '#dc2626', 'aborted': '#d97706', 'unknown': '#64748b'}
TYPES = {'start': '#2563eb', 'running': '#2563eb', 'complete': '#16a34a', 'fail': '#dc2626', 'abort': '#d97706', 'other': '#64748b'}
DISAGREE = {'completed': ('fail', 'abort'), 'failed': ('complete',)}    # the event types that do not fit a state
HEADS = ('No.', 'Run', 'Type', 'Time', 'Event')
LEAST = (44.0, 200.0, 90.0, 140.0, 260.0)
BOX_LEAST, RUN_LEAST, BETWEEN, CHIP_HEIGHT = 150.0, 240.0, 56.0, 18.0
ROW_GAP, STACK_GAP, UNUSED_GAP = 12.0, 8.0, 12.0
Use = tuple[r.Element | None, str]                                      # the matched dataset, or nothing and the text as written


@dataclass
class Run:
    element: r.Element
    inputs: list[Use] = field(default_factory=list)
    outputs: list[Use] = field(default_factory=list)
    job: r.Element | None = None

    @property
    def state(self) -> str:
        return self.element['state'] or 'unknown'

    @property
    def texts(self) -> list[tuple[str, Mapping[str, Any]]]:
        """What stands under the chip: the job as written when it matches none, the start, the end and the note."""
        e = self.element
        found = [('job: ' + e['job'] if e['job'] and self.job is None else '', {})]
        found += [('%s: %s' % (name, e[name]) if e[name] else '', {}) for name in ('started', 'ended')]
        return [(t, style) for t, style in (*found, (e['note'], r.FAINT)) if t]


@dataclass
class Lineage:
    runs: list[Run]
    events: list[tuple[r.Element, r.Element | None]]
    unused: list[r.Element]


def analyse(record: r.Record) -> Lineage:
    """Match the runs to their jobs and datasets and the events to their runs, and add the diagnostics of the rules."""
    if not record.options.get('runlin_record'):
        record.issue('RECORD', 'No name of the record is written (runlin_record)', incomplete=True)
    jobs, datasets, runs = (r.finder(record.kinds[k]) for k in ('job', 'dataset', 'run'))
    out, used = [], set()
    for e in record.kinds['run']:
        run = Run(e, job=jobs.get(g.same(e['job'])))
        if run.job is None:
            record.issue('JOB', 'No job is called %s' % e['job'] if e['job'] else 'This run names no job', e.key)
        for side, uses in (('inputs', run.inputs), ('outputs', run.outputs)):
            for item in g.items_of(e[side]):
                found = datasets.get(g.same(item))
                uses.append((found, item))
                if found:
                    used.add(found.key)
                else:
                    record.issue('DATASET', 'The %s name %s, which is no dataset' % (side, item), e.key)
        if not run.inputs and not run.outputs:
            record.issue('NOIO', 'This run has no inputs and no outputs', e.key)
        if run.state not in STATES:
            record.issue('STATE', 'The state %s is not one of %s' % (run.state, ', '.join(STATES)), e.key, error=True)
        out.append(run)
    events, types = [], {}
    for e in record.kinds['event']:
        found = runs.get(g.same(e['run']))
        events.append((e, found))
        if found is None:
            record.issue('RUN', 'No run is called %s' % e['run'] if e['run'] else 'This event names no run', e.key)
        else:
            types.setdefault(found.key, set()).add(e['type'])
        if e['type'] and e['type'] not in TYPES:
            record.issue('TYPE', 'The type %s is not one of %s' % (e['type'], ', '.join(TYPES)), e.key, error=True)
    for run in out:
        wrong = [t for t in DISAGREE.get(run.state, ()) if t in types.get(run.element.key, ())]
        if wrong:
            record.issue('EVENTSTATE', 'State and events disagree: the run is %s and has the event %s' % (run.state, ', '.join(wrong)), run.element.key)
    unused = [e for e in record.kinds['dataset'] if e.key not in used]
    for e in unused:
        record.issue('UNUSED', 'No run names this dataset', e.key)
    for kind in ('job', 'dataset', 'run'):
        record.repeated(kind)
    if not record.kinds['job']:
        record.issue('EMPTY', 'The record has no job')
    return Lineage(out, events, unused)


def caption(record: r.Record) -> str:
    counts = ', '.join(g.plural(len(record.kinds[k]), k) for k in ('job', 'run', 'dataset', 'event'))
    states = r.counted(tuple(STATES), [e['state'] or 'unknown' for e in record.kinds['run']])
    return counts + (': ' + states if states else '')


def _dataset_texts(e: r.Element, width: float) -> list[r.Para]:
    return [r.para('D%d' % e.number, width, 11, r.BOLD), r.para(e.title, width, 12, r.SEMI),
            r.para(e['id'], width, 11, r.FAINT), r.para(e['note'], width, 11, r.FAINT)]


def _dataset(use: Use, width: float) -> tuple[float, Any]:
    """The height of a dataset box and what draws it at a place; a text that matches no dataset has a dashed outline and no number."""
    e, written = use
    texts = _dataset_texts(e, width - 16) if e else [r.para(written, width - 16, 12, {'font-weight': 400})]
    height = 16 + r.height_of(texts)

    def draw(x: float, y: float) -> list[r.Prim]:
        box = s.rounded(x, y, width, height, r.HEAD_FILL, r.GREY, 6, 1.5) if e else s.rounded(x, y, width, height, r.WHITE, r.SLATE, 6, 1.5, '4 3')
        return [box, *r.stack(texts, x + 8, y + 8)]
    return height, draw


class Layout:
    """The widths of the columns: the input boxes, the run boxes and the output boxes, with the arrows between them."""

    def __init__(self, record: r.Record, lineage: Lineage) -> None:
        boxes, runs = [0.0], [0.0]
        for e in record.kinds['dataset']:
            boxes += [g.widest(e.title, 12), g.widest(e['id'], 11), g.widest(e['note'], 11), r.ceiling('D%d' % e.number, 11)]
        for run in lineage.runs:
            e = run.element
            boxes += [g.widest(text, 12) for found, text in (*run.inputs, *run.outputs) if found is None]
            runs += [g.widest(e.title, 12), g.widest(e['id'], 11), r.chip_width(run.state),
                     r.ceiling('R%d' % e.number, 11), *(g.widest(t, 11) for t, _ in run.texts)]
        self.box = max(BOX_LEAST, 16 + max(boxes))
        self.run = max(RUN_LEAST, 16 + max(runs))
        self.run_x = r.LEFT + self.box + BETWEEN
        self.out_x = self.run_x + self.run + BETWEEN
        self.width = self.out_x + self.box - r.LEFT

    def row(self, run: Run, y: float) -> r.Item:
        """A run with its datasets: each stack of boxes is centred on the row and its arrows share the side of the run box evenly."""
        e, inner = run.element, self.run - 16
        head = [r.para('R%d' % e.number, inner, 11, r.BOLD), r.para(e.title, inner, 12, r.SEMI), r.para(e['id'], inner, 11, r.FAINT)]
        below = [r.para(t, inner, 11, style) for t, style in run.texts]
        sides = [[_dataset(use, self.box) for use in uses] for uses in (run.inputs, run.outputs)]
        stacks = [sum(h for h, _ in boxes) + STACK_GAP * max(0, len(boxes) - 1) for boxes in sides]
        height = max(16 + r.height_of(head) + 4 + CHIP_HEIGHT + 4 + r.height_of(below), *stacks)
        prims: list[r.Prim] = []
        for incoming, boxes, tall in zip((True, False), sides, stacks):
            top = y + (height - tall) / 2
            for k, (h, draw) in enumerate(boxes):
                middle, at = top + h / 2, y + height * (2 * k + 1) / (2 * len(boxes))
                prims += draw(r.LEFT if incoming else self.out_x, top)
                prims += r.arrow((r.LEFT + self.box, middle), (self.run_x, at)) if incoming else r.arrow((self.run_x + self.run, at), (self.out_x, middle))
                top += h + STACK_GAP
        x, chip_y = self.run_x + 8, y + 8 + r.height_of(head) + 4
        prims += [s.rounded(self.run_x, y, self.run, height, r.WHITE, r.BLUE, 8, 1.5), *r.stack(head, x, y + 8),
                  *r.chip(run.state, x, chip_y, CHIP_HEIGHT, STATES.get(run.state, r.GREY)), *r.stack(below, x, chip_y + CHIP_HEIGHT + 4)]
        return s.item(e.key, (r.LEFT, y, self.width, height), prims)

    def rows(self, runs: Iterable[Run], y: float) -> list[r.Item]:
        out: list[r.Item] = []
        for run in runs:
            out.append(self.row(run, y))
            y = g.bottom(out[-1]) + ROW_GAP
        return out


def _strip(job: r.Element, y: float, wide: float) -> r.Item:
    inner = wide - 24
    texts = [r.para('J%d' % job.number, inner, 11, r.BOLD), r.para(job.title, inner, 13, r.BOLD),
             r.para(job['id'], inner, 11, r.FAINT), r.para(job['note'], inner, 11, r.FAINT)]
    height = 16 + r.height_of(texts)
    return s.item(job.key, (r.LEFT, y, wide, height), [s.rounded(r.LEFT, y, wide, height, '#e8f0fe', r.BLUE, 8, 2), *r.stack(texts, r.LEFT + 12, y + 8)])


def _unused(datasets: Sequence[r.Element], y: float, width: float, wide: float) -> list[r.Item]:
    """The boxes of the datasets no run names, in rows; a row is as high as its highest box."""
    each = max(1, int((wide + UNUSED_GAP) // (width + UNUSED_GAP)))
    out: list[r.Item] = []
    for start in range(0, len(datasets), each):
        boxes = [(e, *_dataset((e, ''), width)) for e in datasets[start:start + each]]
        for i, (e, height, draw) in enumerate(boxes):
            x = r.LEFT + i * (width + UNUSED_GAP)
            out.append(s.item(e.key, (x, y, width, height), draw(x, y)))
        y += max(h for _, h, _ in boxes) + STACK_GAP
    return out


def _run_text(e: r.Element, found: r.Element | None) -> str:
    return ('R%d %s' % (found.number, found.title)).strip() if found else e['run'] or 'no run written'


def _event_columns(lineage: Lineage) -> list[float]:
    """The widths of the events table with the least width of its last column."""
    events = lineage.events
    if not events:
        return []
    needs = ([r.ceiling('E%d' % len(events), 13)], [g.widest(_run_text(e, found), 12) for e, found in events],
             [r.chip_width(e['type'] or 'other') for e, _ in events],
             [g.widest(e['time'], 12) for e, _ in events], [w for e, _ in events for w in (g.widest(e.title, 12), g.widest(e['note'], 11))])
    return [max(least, 2 * r.PAD + max(need)) for least, need in zip(LEAST, needs)]


def _event(e: r.Element, found: r.Element | None, y: float, widths: Sequence[float]) -> r.Item:
    inner = [w - 2 * r.PAD for w in widths]
    at, top, word = r.starts(widths), y + r.PAD, e['type'] or 'other'
    columns = {0: [r.para('E%d' % e.number, inner[0], 13, r.BOLD)], 1: [r.para(_run_text(e, found), inner[1], 12, {} if found else r.FAINT)],
               3: [r.para(e['time'], inner[3], 12)], 4: [r.para(e.title, inner[4], 12), r.para(e['note'], inner[4], 11, r.FAINT)]}
    height = max(r.ROW_LEAST, 2 * r.PAD + max(CHIP_HEIGHT, *map(r.height_of, columns.values())))
    prims: list[r.Prim] = []
    for c in range(5):
        prims += r.stack(columns[c], at[c], top) if c in columns else r.chip(word, at[c], top, CHIP_HEIGHT, TYPES.get(word, r.GREY))
    return r.row(e.key, y, widths, height, 1, prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    record = r.read(view, elements, 'x_runlin', 'SBN-RUNLIN', ('dataset', 'job', 'run', 'event'))
    lineage = analyse(record)
    diagnostics.extend(record.issues)
    if not elements:
        return None
    name, space, note = (record.options.get(k, '') for k in ('runlin_record', 'runlin_namespace', 'runlin_note'))
    layout, widths = Layout(record, lineage), _event_columns(lineage)
    wide = max(layout.width, sum(widths), 360.0, g.widest(name, 16) + 24, g.widest(space, 13) + 24, g.widest(note, 11) + 24)
    items: list[r.Item] = []
    head = r.band([[r.para(name, wide - 24, 16, r.BOLD)], [r.para('Namespace' if space else '', wide, 11, r.BOLD), r.para(space, wide - 24, 13)],
                   [r.para(note, wide - 24, 11, r.FAINT)]], wide)
    y = r.TOP                                                            # where the next block starts
    if head:
        items.append(head)
        y = g.bottom(head) + r.GAP
    by_job: dict[str, list[Run]] = {}
    for run in lineage.runs:
        by_job.setdefault(run.job.key if run.job else '', []).append(run)
    for job in record.kinds['job']:
        items.append(_strip(job, y, wide))
        y = g.bottom(items[-1]) + 8
        items += layout.rows(by_job.get(job.key, ()), y) or [s.item('view', (r.LEFT, y, wide, 15.0),
                                                                    [s.label('no runs written', r.LEFT + 12, y + 12, 12, **r.FAINT)])]
        y = g.bottom(items[-1]) + r.GAP
    if '' in by_job:
        items.append(r.heading('Runs without a job', y, wide))
        items += layout.rows(by_job[''], y + 18)
        y = g.bottom(items[-1]) + r.GAP
    if lineage.unused:
        items.append(r.heading('Datasets not used', y, wide))
        boxes = _unused(lineage.unused, y + 18, layout.box, wide)
        items += boxes
        y = max(map(g.bottom, boxes)) + r.GAP
    if lineage.events:
        widths[-1] = wide - sum(widths[:-1])
        items += [r.heading('Events', y, wide), r.head_row(HEADS, widths, y + 18, 2)]
        for e, found in lineage.events:
            items.append(_event(e, found, g.bottom(items[-1]), widths))
        y = g.bottom(items[-1]) + r.GAP
    return items + r.closing(view, elements, record, caption(record), y - r.GAP, wide), None
