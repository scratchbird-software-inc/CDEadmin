##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Asset types and their typed fields (docs/PROJECT_MANAGER.md PM-AST-01, PM-AST-02, PM-AST-08, PM-D24).

A type is a name and an ordered list of fields. Each field has a key, a label and one of these kinds:

``text``, ``number``, ``date``, ``choice``, ``person`` (a name from the local list, PM-D17),
``link_asset`` (another asset), ``link_connection`` (a connection Studio knows) and ``url``.

A ``date`` field may be marked **renewal** or **expiry**; those dates give the asset its status
(ok, due soon, expired) and its reminders. The ``file`` kind of PM-AST-01 is not offered yet: files
are attachments, a shared capability that is not built (docs/ATTACHMENTS.md).
"""

from __future__ import annotations

import math
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

from .store import WorkStoreError

FIELD_TYPES = ('text', 'number', 'date', 'choice', 'person', 'link_asset', 'link_connection', 'url')
DATE_ROLES = ('renewal', 'expiry')
MAX_FIELDS = 60
MAX_TEXT = 2000
MAX_NAME = 200

_KEY = re.compile(r'^[a-z][a-z0-9_]{0,39}$')
_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
_LINE_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_UUID = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
_URI_CREDENTIAL = re.compile(r'\b[a-z][a-z0-9+.-]*://[^\s/@]+:[^\s/@]*@', re.IGNORECASE)
RESERVED_KEYS = ('id', 'name', 'type', 'status', 'version')


class AssetFieldError(WorkStoreError):
    code = 'asset_field_refused'


def clean_line(value: Any, label: str, limit: int, *, required: bool = False) -> str | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise AssetFieldError('%s is required.' % label)
        return None
    if not isinstance(value, str):
        raise AssetFieldError('%s must be text.' % label)
    value = value.strip()
    if _LINE_CONTROL.search(value):
        raise AssetFieldError('%s is one line of text.' % label)
    if len(value) > limit:
        raise AssetFieldError('%s is at most %d characters.' % (label, limit))
    return value


def validate_field(raw: Any, position: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise AssetFieldError('Field %d is not an object.' % (position + 1))
    key = raw.get('key')
    if not isinstance(key, str) or not _KEY.match(key) or key in RESERVED_KEYS:
        raise AssetFieldError('Field %d needs a key of lower case letters, digits and underscores, not one of %s.'
                              % (position + 1, ', '.join(RESERVED_KEYS)))
    label = clean_line(raw.get('label'), 'The label of field "%s"' % key, 80, required=True)
    kind = raw.get('type')
    if kind not in FIELD_TYPES:
        raise AssetFieldError('Field "%s" is one of: %s.' % (key, ', '.join(FIELD_TYPES)))
    field: dict[str, Any] = {'key': key, 'label': label, 'type': kind, 'required': bool(raw.get('required', False))}
    if kind == 'choice':
        choices = raw.get('choices')
        if not isinstance(choices, list) or not 1 <= len(choices) <= 50:
            raise AssetFieldError('Field "%s" needs from 1 to 50 choices.' % key)
        seen, clean = set(), []
        for choice in choices:
            text = clean_line(choice, 'A choice of "%s"' % key, 80, required=True)
            if text.casefold() in seen:
                raise AssetFieldError('Field "%s" lists the choice "%s" twice.' % (key, text))
            seen.add(text.casefold())
            clean.append(text)
        field['choices'] = clean
    elif raw.get('choices'):
        raise AssetFieldError('Only a choice field has choices ("%s").' % key)
    role = raw.get('date_role')
    if role is not None:
        if kind != 'date' or role not in DATE_ROLES:
            raise AssetFieldError('Only a date field can be a renewal or expiry date ("%s").' % key)
        field['date_role'] = role
    return field


def validate_fields(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or len(raw) > MAX_FIELDS:
        raise AssetFieldError('A type has a list of at most %d fields.' % MAX_FIELDS)
    fields = [validate_field(item, index) for index, item in enumerate(raw)]
    keys = [field['key'] for field in fields]
    if len(set(keys)) != len(keys):
        raise AssetFieldError('Two fields have the same key.')
    labels = [field['label'].casefold() for field in fields]
    if len(set(labels)) != len(labels) or 'name' in labels:
        raise AssetFieldError('Field labels must differ from each other and from "Name".')
    return fields


# -- values ---------------------------------------------------------------------------------------------------

def parse_iso_date(text: str) -> date:
    try:
        return datetime.strptime(text, '%Y-%m-%d').date()
    except ValueError:
        raise AssetFieldError('"%s" is not a date written YYYY-MM-DD.' % text[:40])


def normalise_value(field: dict[str, Any], raw: Any, *, link_exists=None) -> Any:
    """The stored form of one value, or ``None`` for an empty one. Raises with the field named."""
    label = field['label']
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    kind = field['type']
    if kind in ('text', 'person', 'link_connection'):
        if not isinstance(raw, str):
            raise AssetFieldError('%s must be text.' % label)
        limit = MAX_TEXT if kind == 'text' else 200
        text = raw.strip()
        if _CONTROL.search(text) or len(text) > limit:
            raise AssetFieldError('%s is at most %d characters of plain text.' % (label, limit))
        if kind != 'text' and _LINE_CONTROL.search(text):
            raise AssetFieldError('%s is one line of text.' % label)
        if _URI_CREDENTIAL.search(text):
            raise AssetFieldError('%s looks like it carries a password; the store holds none.' % label)
        return text
    if kind == 'number':
        if isinstance(raw, bool):
            raise AssetFieldError('%s must be a number.' % label)
        try:
            number = Decimal(str(raw).strip())
        except InvalidOperation:
            raise AssetFieldError('%s must be a number, not "%s".' % (label, str(raw)[:40]))
        if not number.is_finite() or (isinstance(raw, float) and not math.isfinite(raw)):
            raise AssetFieldError('%s must be a finite number.' % label)
        if abs(number) > Decimal('1e15'):
            raise AssetFieldError('%s is too large.' % label)
        return int(number) if number == number.to_integral_value() else float(number)
    if kind == 'date':
        if isinstance(raw, date):
            return raw.isoformat()
        if not isinstance(raw, str):
            raise AssetFieldError('%s must be a date.' % label)
        return parse_iso_date(raw.strip()).isoformat()
    if kind == 'choice':
        text = str(raw).strip()
        for choice in field.get('choices', []):
            if choice.casefold() == text.casefold():
                return choice
        raise AssetFieldError('%s must be one of: %s.' % (label, ', '.join(field.get('choices', []))))
    if kind == 'url':
        text = str(raw).strip()
        parts = urlsplit(text)
        if (parts.scheme not in ('http', 'https') or not parts.netloc or len(text) > 2000
                or _CONTROL.search(text) or ' ' in text):
            raise AssetFieldError('%s must be a web address starting http:// or https://.' % label)
        if parts.password:
            raise AssetFieldError('%s carries a password; the store holds none.' % label)
        return text
    if kind == 'link_asset':
        text = str(raw).strip().lower()
        if not _UUID.match(text):
            raise AssetFieldError('%s must name an asset.' % label)
        if link_exists is not None and not link_exists(text):
            raise AssetFieldError('%s names an asset that does not exist.' % label)
        return text
    raise AssetFieldError('Unknown field kind %s.' % kind)


# -- starter types (PM-AST-02) ------------------------------------------------------------------------------------

def _f(key, label, kind, **extra):
    return {'key': key, 'label': label, 'type': kind, **extra}


STARTER_TYPES: tuple[tuple[str, str, list[dict[str, Any]]], ...] = (
    ('Server', 'A physical or virtual machine', [
        _f('hostname', 'Host name', 'text'), _f('ip_address', 'IP address', 'text'),
        _f('operating_system', 'Operating system', 'text'), _f('location', 'Location', 'text'),
        _f('owner', 'Owner', 'person'), _f('support_ends', 'Support ends', 'date', date_role='expiry'),
    ]),
    ('Database', 'A database Studio or a person manages', [
        _f('engine', 'Engine', 'text'), _f('engine_version', 'Version', 'text'), _f('host', 'Host', 'text'),
        _f('connection', 'Connection', 'link_connection'), _f('server', 'Server', 'link_asset'),
        _f('owner', 'Owner', 'person'), _f('last_seen', 'Last seen', 'date'),
        _f('support_ends', 'Support ends', 'date', date_role='expiry'),
    ]),
    ('Certificate', 'A TLS or signing certificate', [
        _f('subject', 'Subject', 'text'), _f('issuer', 'Issuer', 'text'), _f('used_by', 'Used by', 'link_asset'),
        _f('expires', 'Expires', 'date', date_role='expiry'), _f('owner', 'Owner', 'person'),
    ]),
    ('Licence', 'A software or service licence', [
        _f('vendor', 'Vendor', 'text'), _f('product', 'Product', 'text'), _f('seats', 'Seats', 'number'),
        _f('renews', 'Renews', 'date', date_role='renewal'), _f('owner', 'Owner', 'person'),
        _f('notes', 'Notes', 'text'),
    ]),
    ('Contract', 'A supplier or support contract', [
        _f('vendor', 'Vendor', 'text'), _f('starts', 'Starts', 'date'), _f('ends', 'Ends', 'date', date_role='expiry'),
        _f('value', 'Value', 'number'), _f('owner', 'Owner', 'person'), _f('document', 'Document link', 'url'),
    ]),
    ('Domain', 'A registered domain name', [
        _f('registrar', 'Registrar', 'text'), _f('expires', 'Expires', 'date', date_role='expiry'),
        _f('owner', 'Owner', 'person'), _f('auto_renew', 'Auto renew', 'choice', choices=['Yes', 'No']),
    ]),
    ('Laptop', 'A laptop or workstation', [
        _f('serial_number', 'Serial number', 'text'), _f('assigned_to', 'Assigned to', 'person'),
        _f('purchased', 'Purchased', 'date'), _f('warranty_ends', 'Warranty ends', 'date', date_role='expiry'),
        _f('condition', 'Condition', 'choice', choices=['New', 'Good', 'Worn', 'Retired']),
    ]),
)
