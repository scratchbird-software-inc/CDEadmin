##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Changes to a diagram's SBN text, made on the host.

The browser says what the person did (moved an element, chose a database to add); the text is read and changed here. Only the lines of the property that
changes are written again: comments, order and everything else in the file stay as they are."""

from ..ddn_render import include, parse, short_form
from . import ddn_source as ddn
from .new_diagram import CATALOG
from .sbn_format import upgrade_workspace

STEP = 4


class Source:
    """The lines of one file, with the lines that lie inside a text of several lines set apart."""

    def __init__(self, text):
        self.lines = text.replace('\r\n', '\n').split('\n')
        self._read()

    def _read(self):
        self.inside = parse.long_text_lines(self.lines)

    def text(self):
        return '\n'.join(self.lines)

    def _counts(self, at):
        line = self.lines[at]
        return not self.inside[at] and line.strip() and not line.lstrip().startswith('//')

    def indent(self, at):
        return len(self.lines[at]) - len(self.lines[at].lstrip(' '))

    def end(self, at):
        """The line after the last one that belongs to the block starting at ``at``."""
        last = at
        for n in range(at + 1, len(self.lines)):
            if self.inside[n]:
                last = n
            elif self._counts(n):
                if self.indent(n) <= self.indent(at):
                    break
                last = n
        return last + 1

    def tokens(self, at):
        return [m.group(1).replace('""', '"') if m.group(1) is not None else m.group(2) for m in parse._TOKEN.finditer(self.lines[at].strip())]

    def top(self):
        return [n for n in range(len(self.lines)) if self._counts(n) and self.indent(n) == 0]

    def children(self, at):
        found, level = [], None
        for n in range(at + 1, self.end(at)):
            if self._counts(n):
                level = self.indent(n) if level is None else level
                if self.indent(n) == level:
                    found.append(n)
        return found

    def child(self, at, head):
        return next((n for n in self.children(at) if self.tokens(n)[:1] == [head]), None)

    def replace(self, start, stop, lines):
        self.lines[start:stop] = lines
        self._read()

    def declaration(self, kind, name):
        at = next((n for n in self.top() if self.tokens(n)[:2] == [kind, name]), None)
        if at is None:
            raise ValueError(f'The {kind} {name} is not in this file')
        return at

    def set(self, at, path, value):
        """Write a property of the declaration at ``at``: ``path`` leads to it from the declaration's ``with`` block."""
        for key in ['with', *path[:-1]]:
            found = self.child(at, key)
            if found is None:
                level = self.indent(at) + STEP
                found = at + 1 if key == 'with' else self.end(at)
                self.replace(found, found, [' ' * level + key])
            at = found
        written = ddn.properties({path[-1]: value}, indent=self.indent(at) + STEP).rstrip('\n').split('\n')
        old = self.child(at, path[-1])
        if old is None:
            self.replace(self.end(at), self.end(at), written)
        else:
            self.replace(old, self.end(old), written)


def _checked(snapshot):
    snapshot = upgrade_workspace(snapshot)
    try:
        ddn.validate_workspace({key: snapshot[key] for key in ('format', 'entry', 'view', 'files')}, 'diagram')
    except (KeyError, TypeError):
        raise ValueError('Invalid diagram workspace') from None
    if short_form.is_short(str(snapshot['files'][snapshot['entry']])):
        raise ValueError('This diagram is written in the short form of SBN, which can only be changed in its text')
    return snapshot


def _swap_panels(source, at, drawn, target, dx, dy):
    """A panel of a dashboard stands in a cell of a grid: one that is moved changes places with the panel it is dropped on."""
    places = {}
    for item in drawn['items']:                                     # the first piece of a panel is its frame
        if item.get('layer') == 'content' and item.get('target'):
            places.setdefault(item['target'], item['bounds'])
    here = places.get(target)
    if here is None:
        raise ValueError('This element has a fixed place in this kind of diagram')
    x, y = here['x'] + here['width'] / 2 + dx, here['y'] + here['height'] / 2 + dy
    other = next((name for name, b in places.items() if b['x'] <= x <= b['x'] + b['width'] and b['y'] <= y <= b['y'] + b['height']), None)
    if other is None:
        raise ValueError('Drop the panel on another panel to change places with it')
    if other == target:
        return
    step = at
    for key in ('with', 'projection', 'options', 'panels'):
        step = source.child(step, key) if step is not None else None
    found = {}
    for n in source.children(step) if step is not None else ():
        named = source.child(n, 'target')
        name = source.child(named, 'id') if named is not None else None
        layout = source.child(n, 'layout')
        if name is not None and layout is not None:
            found.setdefault(source.tokens(name)[1], layout)
    if target not in found or other not in found:
        raise ValueError('The place of this panel is not written in the file, so it cannot be moved here')
    first, second = sorted((found[target], found[other]))
    upper, lower = source.lines[first:source.end(first)], source.lines[second:source.end(second)]
    source.replace(second, source.end(second), upper)               # the later one first, so that the other line numbers stay right
    source.replace(first, first + len(upper), lower)


def place(snapshot, target, dx, dy):
    """The diagram with an element moved by (dx, dy) from where it is drawn now, and kept there."""
    from ..ddn_render.scene import build_scene
    snapshot = _checked(snapshot)
    files, entry, view = snapshot['files'], snapshot['entry'], snapshot['view']
    drawn = build_scene(include.merged(files, entry)[0], view)
    origin = (drawn.get('origins') or {}).get(target)
    if origin is None:
        source = Source(files[entry])
        at = source.declaration('view', drawn['view'])
        if source.tokens(at)[3:] == ['panels.composed@1']:
            _swap_panels(source, at, drawn, target, dx, dy)
            return {**snapshot, 'files': {**files, entry: source.text()}}
        raise ValueError('This element has a fixed place in this kind of diagram')
    source = Source(files[entry])
    at = source.declaration('view', drawn['view'])
    use = None
    for n in source.children(at):
        node = parse.parse_tree(source.lines[n].strip())[0]
        if node.head == 'use':
            include._requalify(node, entry, entry)
            if node.tokens[1] == target:
                use = n
                break
    if use is None:
        file, mark, name = target.rpartition(include.MARK)
        named = ddn.quoted(name) if not mark else ddn.quoted(file) + include.MARK + ddn.quoted(name)
        end = source.end(at)
        source.replace(end, end, ['', ' ' * (source.indent(at) + STEP) + 'use ' + named])
        use = end + 1
    source.set(use, ['position'], {'x': round(origin[0] + dx, 2), 'y': round(origin[1] + dy, 2)})
    source.set(use, ['pinned'], True)
    return {**snapshot, 'files': {**files, entry: source.text()}}


def _objects(text):
    """The declarations of a catalog's file without its own views: the diagram's view chooses what it shows."""
    source = Source(text)
    for at in reversed(source.top()):
        if source.tokens(at)[:1] == ['view']:
            stop = source.end(at)
            while stop < len(source.lines) and not source.lines[stop].strip():
                stop += 1
            source.replace(at, stop, [])
    return source.text()


def _plain(value):
    """A property as it is read, back to lists and dictionaries that can be written."""
    if isinstance(value, dict):
        if set(value) == {'items'}:
            return [_plain(item) for item in value['items']]
        return {key: _plain(item) for key, item in value.items()}
    if value in (['empty', 'list'], ['empty', 'record']):
        return [] if value[1] == 'list' else {}
    return True if value is True else value


def add_catalog(snapshot, contribution, resource_ids=None):
    """Put a database's relations, or those of ``resource_ids``, in a diagram, with the nested regions they belong to (``catalog_diagrams``)."""
    snapshot = _checked(snapshot)
    relations = contribution['relations']
    chosen = [r for r in relations if resource_ids is None or r['resource_id'] in resource_ids]
    if not chosen:
        raise ValueError("The object is not drawn in its database's catalog diagram")
    file, entry = contribution['file'], snapshot['entry']
    catalog = contribution['snapshot']
    files = {**snapshot['files'], file: _objects(catalog['files'][catalog['entry']])}
    source = Source(files[entry])
    if not any(source.tokens(n) == ['include', file] for n in source.top()):
        source = Source(files[entry].rstrip() + '\n\ninclude ' + ddn.quoted(file) + '\n')
    at = source.declaration('view', snapshot['view'])
    record = next(r for r in parse.read_document(source.text())['records'] if r.kind == 'view' and r.id == snapshot['view'])
    if str(record.props.get('profile') or record.role) not in CATALOG:
        raise ValueError('A database can be added to a crow\'s foot ERD or a relations graph, not to this type of diagram.')
    # Adding a database again replaces its file; what is no longer in it leaves the diagram
    present = {r['key'] for r in relations}

    def kept(items):
        return [item for item in items if not (isinstance(item, dict) and item.get('file') == file and item.get('id') not in present)]

    before = _plain((record.props.get('selection') or {}).get('include', []))
    selection = kept(before)
    dropped, added = len(before) - len(selection), 0
    for relation in chosen:
        item = {'id': relation['key'], 'file': file}
        if item not in selection:
            selection.append(item)
            added += 1
    regions = [{**region, 'members': kept(region.get('members') or [])} for region in _plain(record.props.get('regions') or {'items': []})]
    known = {region['id']: region for region in contribution['regions']}
    needed = set()
    for relation in chosen:
        region = relation['region']
        while region and region not in needed:
            needed.add(region)
            region = known.get(region, {}).get('parent')
    have = {region['id']: region for region in regions}
    for region in contribution['regions']:
        if region['id'] in needed and region['id'] not in have:
            have[region['id']] = {**region, 'members': []}
            regions.append(have[region['id']])
    for relation in chosen:
        item = {'id': relation['key'], 'file': file}
        if item not in have[relation['region']]['members']:
            have[relation['region']]['members'].append(item)
    if added or dropped or regions != _plain(record.props.get('regions') or {'items': []}):
        source.set(at, ['selection', 'include'], selection)
        source.set(at, ['regions'], regions)
    files[entry] = source.text()
    _text, missing = include.merged(files, entry)
    if missing:
        raise ValueError(missing[0]['message'])
    return {'snapshot': {**snapshot, 'files': files}, 'added': added, 'dropped': dropped, 'selected': len(selection),
            'warnings': list(contribution.get('warnings') or [])}
