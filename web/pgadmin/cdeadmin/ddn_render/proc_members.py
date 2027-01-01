##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Helpers of the drawings whose elements own members (the image regions of a wireframe, the fields of a dimensional model): who is in the view, which
members an element has, which member a connector ends at, and the relations drawn with the shared connector drawing (:mod:`edges`)."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from . import edges, parse
from .proc_shared_lii import deep


def ids(value: Any) -> list[str]:
    """The ids of a list of references (``members``, ``selection.include``), written as ``item`` records or plain names."""
    items = value.get('items') if isinstance(value, Mapping) else value
    out = []
    for i in items if isinstance(items, list) else []:
        key = (i.get('id') or i.get('name')) if isinstance(i, Mapping) else i
        if key is not None:
            out.append(str(key))
    return out


def texts(value: Any) -> list[str]:
    """A list of texts; numbers are shown as they are written."""
    items = value.get('items') if isinstance(value, Mapping) else value
    if items is None or items is True:
        return []
    return [str(i) for i in (items if isinstance(items, list) else [items]) if not isinstance(i, Mapping) and i is not None]


def chosen(view: parse.Record, document: Mapping[str, Any]) -> tuple[list[parse.Record], list[parse.Record]]:
    """The elements and relations of the view. A view that has no list shows everything; one whose list is written empty (a new diagram) shows nothing."""
    include = deep(view.props, 'selection', 'include')
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    relations = [r for r in document['records'] if r.kind == 'relation']
    if not isinstance(include, Mapping):
        return list(elements.values()), relations
    wanted = dict.fromkeys(ids(include))
    return [elements[i] for i in wanted if i in elements], [r for r in relations if r.id in wanted]


def owned(document: Mapping[str, Any], role: str) -> dict[str, list[parse.Record]]:
    """The members of one role of every element: those it lists, in its order, then those that only name it as their ``content.parent``, by their
    ``ordinal``."""
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    out: dict[str, list[parse.Record]] = {}
    for owner in elements.values():
        listed = [elements[i] for i in dict.fromkeys(ids(owner.props.get('members'))) if i in elements and elements[i].role == role and i != owner.id]
        if listed:
            out[owner.id] = listed
    placed = {m.id for members in out.values() for m in members}
    rest = []
    for r in elements.values():
        parent = deep(r.props, 'content', 'parent')
        parent = str(parent.get('id') or parent.get('name')) if isinstance(parent, Mapping) else parent
        if r.role == role and r.id not in placed and isinstance(parent, str) and parent in elements and parent != r.id:
            ordinal = deep(r.props, 'content', 'ordinal')
            rest.append((float(ordinal) if isinstance(ordinal, (int, float)) else float('inf'), parent, r))
    for _ordinal, parent, r in sorted(rest, key=lambda e: e[0]):
        out.setdefault(parent, []).append(r)
    return out


def named(reference: str, members: Iterable[parse.Record]) -> parse.Record | None:
    """The member with this id, else the one with this name."""
    members = list(members)
    return next((m for m in members if m.id == reference), None) or next((m for m in members if reference in (m.props.get('name'), m.props.get('title'))), None)


def ends(relation: parse.Record) -> list[tuple[str, str | None]]:
    """The two ends of a connector as (element id, member or None)."""
    out: list[tuple[str, str | None]] = [(e, None) for e in relation.endpoints[:2]]
    for at, item in enumerate((deep(relation.props, 'endpoints', 'items') or [])[:2]):
        member = item.get('member') if isinstance(item, Mapping) else None
        member = (member.get('id') or member.get('name')) if isinstance(member, Mapping) else member
        if member is not None and at < len(out):
            out[at] = (out[at][0], str(member))
    return out if len(out) == 2 else []


def captioned(relation: parse.Record, text: str) -> Mapping[str, Any]:
    """The relation's properties with this caption; an empty one hides the label (the shared drawing would show the relation's id)."""
    if text:
        return {**relation.props, 'title': text}
    label = relation.props.get('label')
    return {**relation.props, 'label': {**(label if isinstance(label, Mapping) else {}), 'visible': False}}


def connect(nodes: Sequence[edges.Node], relations: Sequence[edges.Relation], view: parse.Record, profile: str, diagnostics: list[dict[str, Any]],
            spacing: Mapping[str, float] | None = None) -> list[dict[str, Any]]:
    """The items of the relations, drawn by the shared connector drawing; ``spacing`` holds the type's own ``layout`` distances, which the view's win over."""
    if not relations:
        return []
    page = deep(view.props, 'background', 'color')
    props = {**view.props, 'layout': {**(spacing or {}), **(view.props.get('layout') or {})}}
    drawn, notes = edges.draw_relations(nodes, relations, profile=profile, view=props, page=page if isinstance(page, str) else '#ffffff')
    diagnostics.extend(notes)
    return drawn
