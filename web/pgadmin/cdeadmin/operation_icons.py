"""Composed icons for operations: the object kind is the base icon and the verb class is a badge.

The key is ``operation.<verb class>.<resource kind>``; the front end draws it (icons/registry.js). The map from the first word
of an operation id to its verb class is ``ui_descriptors/operation_icons.json``. An unknown word gets the ``other`` badge.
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
    word = re.split(r'[_\-.\s]', str(operation_id or '').strip().lower())[0]
    return _doc()['verbs'].get(word, 'other')


def operation_icon_key(operation_id, resource_kind):
    kind = re.sub(r'[^a-z0-9]+', '_', str(resource_kind or '').strip().lower()).strip('_') or 'unknown'
    return f'operation.{verb_class(operation_id)}.{kind}'
