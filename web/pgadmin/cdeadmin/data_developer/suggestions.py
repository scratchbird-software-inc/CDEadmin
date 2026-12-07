##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Suggested masking rules (docs/DATA_DEVELOPER.md DD-TD-04): proposals the person confirms, never applied on their own.

A suggestion comes from a column's name and, when sample values are given, from what the values look like (an e-mail address, a
card number that passes the Luhn check, a phone number, a social-insurance style number). Each suggestion carries its ``reason``
and a ``basis`` (``name``, ``content`` or both) so the person can see why. A column that looks like a key is suggested ``keep`` so
joins still work (with a note to give key and foreign keys one ``domain``). A column nothing matches gets no suggestion: the report
of a copy lists it as unmasked.

The name lists below are generic words written for this project; they are not taken from any person's data.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

FIRST_NAMES = ('Alex', 'Blair', 'Casey', 'Dana', 'Eden', 'Finley', 'Gray', 'Harper', 'Indigo', 'Jordan', 'Kai', 'Logan', 'Morgan',
               'Nico', 'Oakley', 'Parker', 'Quinn', 'Riley', 'Sage', 'Taylor', 'Uma', 'Vale', 'Wren', 'Xan', 'Yael', 'Zion')
LAST_NAMES = ('Ashdown', 'Birchwood', 'Cartwright', 'Dunmore', 'Eastwick', 'Fairbanks', 'Greystone', 'Hollis', 'Ironside', 'Kingsley',
              'Lockhart', 'Marlowe', 'Northcott', 'Oakhurst', 'Pemberton', 'Ravenscroft', 'Stanhope', 'Thornbury', 'Underhill',
              'Vandermeer', 'Whitlock', 'Yarrow')

_NAME_RULES: tuple[tuple[re.Pattern, dict[str, Any], str], ...] = (
    (re.compile(r'(pass(word|wd)?|secret|token|api_?key|private_?key|credential|salt)', re.I), {'rule': 'null'},
     'the name says it holds a secret'),
    (re.compile(r'(e_?mail)', re.I), {'rule': 'hash', 'length': 16}, 'the name says it is an e-mail address'),
    (re.compile(r'(first_?name|given_?name|forename)', re.I), {'rule': 'fake', 'values': list(FIRST_NAMES)}, 'the name says it is a first name'),
    (re.compile(r'(last_?name|sur_?name|family_?name)', re.I), {'rule': 'fake', 'values': list(LAST_NAMES)}, 'the name says it is a last name'),
    (re.compile(r'(phone|mobile|cell|fax|tel(ephone)?)(_|$|number|no)', re.I), {'rule': 'partial', 'keep_first': 0, 'keep_last': 2},
     'the name says it is a phone number'),
    (re.compile(r'(ssn|(^|_)sin($|_)|social_?(insurance|security)|national_?id|tax_?id|passport)', re.I), {'rule': 'hash', 'length': 12},
     'the name says it is a government identifier'),
    (re.compile(r'(card_?(number|no)|credit_?card|iban|account_?(number|no))', re.I), {'rule': 'partial', 'keep_first': 0, 'keep_last': 4},
     'the name says it is a card or account number'),
    (re.compile(r'(birth|dob)', re.I), {'rule': 'shuffle'}, 'the name says it is a date of birth'),
    (re.compile(r'(street|address|addr|postal|zip|post_?code)', re.I), {'rule': 'hash', 'length': 12}, 'the name says it is an address'),
    (re.compile(r'(salary|wage|income|balance|amount)', re.I), {'rule': 'shuffle'}, 'the name says it is a monetary amount'),
    (re.compile(r'(ip_?addr|ip$)', re.I), {'rule': 'hash', 'length': 12}, 'the name says it is an IP address'),
    (re.compile(r'(^|_)name$', re.I), {'rule': 'hash', 'length': 12}, 'the name says it is a name'),
)
_KEY = re.compile(r'(^id$|_id$|^id_|_key$|_fk$|_pk$|uuid|guid)', re.I)

_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
_PHONE = re.compile(r'^\+?[0-9][0-9 ().\-]{6,18}[0-9]$')
_GOV = re.compile(r'^\d{3}[- ]?\d{2,3}[- ]?\d{3,4}$')


def luhn(digits: str) -> bool:
    """The Luhn check of a card number: 13 to 19 digits whose check sum is a multiple of ten."""
    if not digits.isdigit() or not 13 <= len(digits) <= 19:
        return False
    total = 0
    for index, char in enumerate(reversed(digits)):
        number = int(char)
        if index % 2:
            number = number * 2 - 9 if number * 2 > 9 else number * 2
        total += number
    return total % 10 == 0


def _content(samples: Iterable[Any]) -> tuple[dict[str, Any], str] | None:
    """A rule from what at least 60% of the non-empty sample values look like."""
    values = [str(v).strip() for v in samples if v is not None and str(v).strip()]
    if len(values) < 3:
        return None
    def share(test) -> bool:
        return sum(1 for v in values if test(v)) / len(values) >= 0.6
    if share(lambda v: bool(_EMAIL.match(v))):
        return {'rule': 'hash', 'length': 16}, 'most values look like e-mail addresses'
    if share(lambda v: luhn(re.sub(r'[ -]', '', v))):
        return {'rule': 'partial', 'keep_first': 0, 'keep_last': 4}, 'most values pass the card number check'
    if share(lambda v: bool(_GOV.match(v))):
        return {'rule': 'hash', 'length': 12}, 'most values look like identification numbers'
    if share(lambda v: bool(_PHONE.match(v))):
        return {'rule': 'partial', 'keep_first': 0, 'keep_last': 2}, 'most values look like phone numbers'
    return None


def suggest_rules(columns: Sequence[Mapping[str, Any]], samples: Mapping[tuple[str, str], Sequence[Any]] | None = None) -> list[dict[str, Any]]:
    """Proposals for the given columns: ``[{'table', 'column', 'rule': {...}, 'basis', 'reason'}]``.

    ``columns`` is ``[{'table': ..., 'name': ..., 'key': bool (optional)}]``; ``samples`` maps ``(table, column)`` to a few values.
    A column with no match is not listed."""
    out = []
    for column in columns:
        table, name = str(column.get('table') or ''), str(column.get('name') or '')
        if not table or not name:
            continue
        by_name = next(((dict(rule), reason) for pattern, rule, reason in _NAME_RULES if pattern.search(name)), None)
        by_content = _content((samples or {}).get((table, name), ())) if samples else None
        if column.get('key') or (_KEY.search(name) and by_name is None and by_content is None):
            out.append({'table': table, 'column': name, 'rule': {'rule': 'keep'}, 'basis': 'name',
                        'reason': 'it looks like a key: keep it so rows still join (give a key and its foreign keys one domain to mask it)'})
            continue
        if by_name and by_content and by_name[0] != by_content[0]:
            chosen = by_content                                  # what the values look like beats what the column is called
            basis, reason = 'content', '%s (the name suggests: %s)' % (by_content[1], by_name[1])
        elif by_content:
            chosen, basis, reason = by_content, 'content', by_content[1]
        elif by_name:
            chosen, basis, reason = by_name, 'name', by_name[1]
        else:
            continue
        if by_name and by_content and by_name[0] == by_content[0]:
            basis = 'name and content'
        out.append({'table': table, 'column': name, 'rule': chosen[0], 'basis': basis, 'reason': reason})
    return out


def accepted_plan_rules(suggestions: Iterable[Mapping[str, Any]], accepted: Iterable[tuple[str, str]]) -> dict[str, dict[str, Any]]:
    """The rules the person accepted, shaped for ``MaskingPlan``: only the (table, column) pairs they confirmed."""
    chosen = set(accepted)
    rules: dict[str, dict[str, Any]] = {}
    for item in suggestions:
        if (item['table'], item['column']) in chosen:
            rules.setdefault(item['table'], {})[item['column']] = item['rule']
    return rules


_INTEGER_BITS = (('smallint', 4), ('tinyint', 2), ('mediumint', 6), ('bigint', 18), ('hugeint', 18), ('int8', 18), ('int2', 4),
                 ('int4', 9), ('integer', 9), ('serial', 9), ('int', 9))
_TEXT_LENGTH = re.compile(r'(?:var)?char(?:acter)?(?:\s+varying)?\s*\(\s*(\d{1,6})\s*\)', re.IGNORECASE)


def fit_to_type(rule: Mapping[str, Any], native_type: str | None) -> dict[str, Any]:
    """The same rule, adjusted so the masked value fits the column it will be written to: a hash of an integer column is an integer
    with as many digits as the column holds, and a hash or a partial value of a short text column is cut to its length. A rule that
    needs no adjustment, or a column whose type is not known, is returned unchanged."""
    out = dict(rule)
    kind = str(native_type or '').strip().lower()
    if not kind:
        return out
    if out.get('rule') == 'hash':
        digits = next((digits for word, digits in _INTEGER_BITS if re.fullmatch(r'%s(\s*\(.*\))?(\s+unsigned)?' % word, kind)), None)
        if digits is not None:
            out['as'] = 'integer'
            out['digits'] = min(int(out.get('digits', 12)), digits)
            out.pop('length', None)
            return out
        found = _TEXT_LENGTH.search(kind)
        if found:
            out['length'] = max(1, min(int(out.get('length', 16)), int(found.group(1))))
    return out
