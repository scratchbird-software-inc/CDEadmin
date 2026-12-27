"""Composed icons for operations: the verb class is a badge on a base icon.

The key is ``operation.<verb class>.<resource kind>[.<subject>][.q_<qualifier>]``; the front end draws it (icons/registry.js). The base is the
icon of the object kind, or, when a word of the operation id names a subject (a cache, a key, a log), the glyph of that
subject. The maps from the first word of an operation id to its verb class and from the later words to a subject are in
``ui_descriptors/operation_icons.json``. Where operations would still share one icon, a qualifier word adds a small glyph
(the last key segment). An unknown verb gets the ``other`` badge.
"""
import json
import os
import re

_PATH = os.path.join(os.path.dirname(__file__), 'ui_descriptors', 'operation_icons.json')
_DOC = None


def _doc():
    global _DOC
    if _DOC is None:
        with open(_PATH, encoding='utf-8') as handle:
            _DOC = json.load(handle)
    return _DOC


def verb_classes():
    return tuple(_doc()['classes'])


def verb_class(operation_id):
    words = re.split(r'[_\-.\s]', str(operation_id or '').strip().lower())
    verbs = _doc()['verbs']
    if words[0] == 'editor' and len(words) > 2:
        # editor_<subject>_<action>: the action, when it is a verb, says more than the word editor
        for word in reversed(words[2:]):
            if word in verbs and verbs[word] != 'edit':
                return verbs[word]
    return verbs.get(words[0], 'other')


def subject_classes():
    return tuple(_doc()['subjects']['classes'])


def subject_class(operation_id):
    """The subject named by a word after the verb, or '' when none does."""
    subjects = _doc()['subjects']
    override = subjects.get('overrides', {}).get(str(operation_id or '').strip().lower())
    if override:
        return override
    generic = None
    for word in re.split(r'[_\-.\s]', str(operation_id or '').strip().lower())[1:]:
        found = subjects['words'].get(word)
        if not found:
            continue
        if found not in subjects['generic']:
            return found
        generic = generic or found
    return generic or ''


def qualifier_classes():
    return tuple(_doc()['qualifiers']['classes'])


def qualifier_class(operation_id):
    """The qualifier that tells this operation from the others with the same icon, or '' (generated, see tools/)."""
    return _doc()['qualifiers']['operations'].get(str(operation_id or '').strip().lower(), '')


def operation_icon_key(operation_id, resource_kind):
    kind = re.sub(r'[^a-z0-9]+', '_', str(resource_kind or '').strip().lower()).strip('_') or 'unknown'
    key = f'operation.{verb_class(operation_id)}.{kind}'
    subject = subject_class(operation_id)
    if subject:
        key = f'{key}.{subject}'
    qualifier = qualifier_class(operation_id)
    return f'{key}.q_{qualifier}' if qualifier else key
