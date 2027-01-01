##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Block diagram on a column grid, ``block.grid@1`` (``BLOCK-RULES.md``): blocks and group blocks fill the columns in source order and wrap, a block may span columns, a group
block holds its own grid, and arrows run around the blocks.

A member of a group block is drawn in the group and not at the top level. The rules give no sizes, so these are Studio's: columns are equally wide, at least 150 and as wide as
the longest word or the widest group needs; a block is at least 56 high and fills its cell; rows and columns are 64 apart (``layout.gap`` and ``layout.row_gap`` of the view
change that), which leaves room for the arrows; a group has a title band of 46 and 24 around its grid. A group inside a group is drawn the same way, and a group that would hold
itself stays at the top level."""

from __future__ import annotations

from typing import Any, Mapping, NamedTuple, Sequence

from . import edges, parse
from . import proc_boards_common as b
from . import proc_kit_quality as kit

LEAST_W, LEAST_H, MOST_WORD = 150.0, 56.0, 320.0
GAP, BAND, PAD, SIZE = 64.0, 46.0, 24.0, 15.0


class Cell(NamedTuple):
    record: parse.Record
    row: int
    column: int
    span: int


def cells_of(records: Sequence[parse.Record], columns: int, spans: Mapping[str, int]) -> list[Cell]:
    """Each block in its row: a block that does not fit the rest of a row starts the next one."""
    out, row, at = [], 0, 0
    for record in records:
        span = min(spans[record.id], columns)
        if at and at + span > columns:
            row, at = row + 1, 0
        out.append(Cell(record, row, at, span))
        at += span
    return out


def parents_of(found: b.Chosen, diagnostics: list[dict[str, Any]]) -> dict[str, str]:
    """The group each block is in. The first group that names a block holds it; a second one is the error the rules name."""
    shown = {r.id for r in found.elements}
    parent: dict[str, str] = {}
    titles = {r.id: kit.title_of(r) for r in found.elements}
    for group in found.elements:
        if group.role != 'container':
            continue
        for member in dict.fromkeys(b.members(group)):
            if member not in shown:
                continue
            above, seen = group.id, {member}
            while above in parent and above not in seen:
                seen.add(above)
                above = parent[above]
            if member in parent:
                diagnostics.append(b.issue('SBN-GRID-PARENT', 'error', '"%s" is in two group blocks; it is drawn in "%s"' % (titles[member], titles[parent[member]]), member))
            elif above in seen:
                diagnostics.append(b.issue('SBN-GRID-PARENT', 'error', 'The group block "%s" would hold itself' % titles[member], member))
            else:
                parent[member] = group.id
    return parent


class Grid:
    """The sizes and places of one view: widths are found from the inside out, then given from the outside in."""

    def __init__(self, view: parse.Record, found: b.Chosen, diagnostics: list[dict[str, Any]]) -> None:
        layout = view.props.get('layout') if isinstance(view.props.get('layout'), Mapping) else {}
        number = lambda key: float(layout[key]) if isinstance(layout.get(key), (int, float)) and not isinstance(layout.get(key), bool) and layout[key] >= 0 else GAP
        self.gap, self.row_gap = number('gap'), number('row_gap')
        self.specs = {r.id: b.card_spec(r, found, view) for r in found.elements}
        self.parent = parents_of(found, diagnostics)
        self.inside: dict[str, list[parse.Record]] = {r.id: [] for r in found.elements if r.role == 'container'}
        by_id = {r.id: r for r in found.elements}
        for group in found.elements:
            if group.role == 'container':
                self.inside[group.id] = [by_id[m] for m in dict.fromkeys(b.members(group)) if self.parent.get(m) == group.id]
        self.top = [r for r in found.elements if r.id not in self.parent]
        columns = b.whole(layout.get('columns'))
        self.columns = {'': columns if columns and columns > 0 else 3}
        self.spans: dict[str, int] = {}
        for record in found.elements:
            setting = kit.section(record.props, 'x_grid')
            self.spans[record.id] = max(1, b.whole(setting.get('span')) or 1)
            if record.role == 'container':
                own = b.whole(setting.get('columns'))
                self.columns[record.id] = own if own and own > 0 else max(1, min(3, len(self.inside[record.id])))
        for record in found.elements:
            most = self.columns[self.parent.get(record.id, '')]
            if self.spans[record.id] > most:
                diagnostics.append(b.issue('SBN-GRID-SPAN', 'warning', '"%s" spans %d columns but its grid has %d, so it is drawn full width'
                                           % (kit.title_of(record), self.spans[record.id], most), record.id))
        self.cells = {key: cells_of(self.inside[key] if key else self.top, count, self.spans) for key, count in self.columns.items()}
        self.boxes: dict[str, b.Box] = {}
        self.column_w: dict[str, float] = {}
        self.heights: dict[str, list[float]] = {}
        self._place('', b.LEFT, b.TOP, self._column('') * self.columns[''] + self.gap * (self.columns[''] - 1), 0.0)

    def size(self, ident: str) -> float:
        return SIZE * self.specs[ident].size / 16

    def _least(self, record: parse.Record) -> float:
        """The least width of a block."""
        spec, size = self.specs[record.id], self.size(record.id)
        word = max([0.0] + [b.width_of(w, size, 600, spec.font) for w in spec.title.split()])
        least = max(LEAST_W, min(MOST_WORD, word) + 25)
        if record.role == 'container' and self.inside[record.id]:
            count = self.columns[record.id]
            least = max(least, self._column(record.id) * count + self.gap * (count - 1) + 2 * PAD)
        return least

    def _column(self, key: str) -> float:
        """The least width of the columns of a grid."""
        if key not in self.column_w:
            self.column_w[key] = max([LEAST_W] + [(self._least(c.record) - self.gap * (c.span - 1)) / c.span for c in self.cells[key]])
        return self.column_w[key]

    def _wide(self, key: str, room: float, cell: Cell) -> float:
        count = self.columns[key]
        return (room - self.gap * (count - 1)) / count * cell.span + self.gap * (cell.span - 1)

    def _rows(self, key: str, room: float) -> list[float]:
        """The heights of the rows of a grid that is ``room`` wide."""
        rows = [0.0] * (max((c.row for c in self.cells[key]), default=-1) + 1)
        for cell in self.cells[key]:
            wide = self._wide(key, room, cell)
            spec, size = self.specs[cell.record.id], self.size(cell.record.id)
            if cell.record.role == 'container':
                inner = self._rows(cell.record.id, wide - 2 * PAD)
                high = self.band(cell.record.id, wide) + max(24.0, sum(inner) + self.row_gap * (len(inner) - 1)) + PAD
            else:
                high = 20 + len(b.lines_of(spec.title, wide - 24, size, 600, spec.font)) * size * 1.25
            rows[cell.row] = max(rows[cell.row], high, LEAST_H)
        self.heights[key] = rows
        return rows

    def title(self, ident: str, wide: float) -> list[str]:
        return b.lines_of(self.specs[ident].title, wide - 40, self.size(ident), 700, self.specs[ident].font, most=3)

    def band(self, ident: str, wide: float) -> float:
        return BAND + max(0, len(self.title(ident, wide)) - 1) * self.size(ident) * 1.25

    def _place(self, key: str, x: float, y: float, room: float, high: float) -> None:
        """Every block of a grid at its place; rows share the height left over when the group is higher than its grid."""
        rows = self._rows(key, room) if not key else self.heights[key]
        spare = max(0.0, high - sum(rows) - self.row_gap * (len(rows) - 1)) / len(rows) if rows else 0.0
        tops = [y]
        for row in rows:
            tops.append(tops[-1] + row + spare + self.row_gap)
        step = (room + self.gap) / self.columns[key]
        for cell in self.cells[key]:
            ident = cell.record.id
            box = (x + cell.column * step, tops[cell.row], self._wide(key, room, cell), rows[cell.row] + spare)
            self.boxes[ident] = box
            if cell.record.role == 'container':
                band = self.band(ident, box[2])
                self._place(ident, box[0] + PAD, box[1] + band, box[2] - 2 * PAD, box[3] - band - PAD)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    found = b.chosen(view, document)
    grid = Grid(view, found, diagnostics)
    depth = {}
    for record in found.elements:
        above, n = grid.parent.get(record.id), 0
        while above is not None:
            above, n = grid.parent.get(above), n + 1
        depth[record.id] = n
    groups, names, blocks, nodes, borders = [], [], [], [], []
    for record in sorted(found.elements, key=lambda r: depth[r.id]):
        box, spec, size = grid.boxes[record.id], grid.specs[record.id], grid.size(record.id)
        if record.role == 'container':
            text = grid.title(record.id, box[2])
            prims = [kit.rounded(*box, spec.fill, spec.border or spec.symbol, 6, spec.outline_width),
                     b.status_dot(spec, box[0] + box[2] - 9, box[1] + 9)]
            x, y, w, h = box
            borders += [(x, y, w, 1), (x, y + h, w, 1), (x, y, 1, h), (x + w, y, 1, h)]
            groups.append(kit.item(record.id, kit.bounds(*box), prims))
            if text:                                                            # above the lines, on a plate in the colour of the group: a line to a member may pass behind it
                plate = (x + 10, y + 5, max(b.width_of(t, size, 700, spec.font) for t in text) + 8, len(text) * size * 1.25 + 4)
                borders.append(plate)
                names.append(kit.item(record.id, kit.bounds(*plate), [kit.box(*plate, spec.fill, 'none', 0), *b.text_lines(
                    text, x + 14, y + 8 + size, size, size * 1.25, spec.font, fill=spec.text_colour, **{'font-weight': 700})]))
        else:
            blocks.append(kit.item(record.id, kit.bounds(*box), b.text_block(spec, box, size, 6)))
        nodes.append(edges.Node(record.id, b.FRAME if grid.inside.get(record.id) else record.role, box))
    drawn = b.arrows(view, found, nodes, diagnostics, {'port_clearance': 12}, edging=borders)
    return b.finished(view, found, [*groups, *drawn, *names, *blocks])
