##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The masking engine of a masked copy (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05).

A *plan* says, per column, what a copied value becomes. It is applied to batches of rows by whatever copies the data; this module
moves no data and knows no engine.

Rules (DD-TD-03):

* ``keep``: the value is copied as it is (an explicit choice; a column with no rule is also copied, but the report lists it as
  *unmasked*).
* ``null``: the value becomes NULL (refused for a column declared not null).
* ``fixed``: every value becomes one given value.
* ``hash``: a keyed hash of the value (hex text, or an integer of ``digits`` digits).
* ``fake``: a value chosen from a given list by the keyed hash of the value.
* ``shuffle``: the values of the column are permuted among the rows **of one batch** (the report says so).
* ``partial``: the first ``keep_first`` and last ``keep_last`` characters are kept and the rest replaced by ``mask_char``; a value
  too short to hide anything is masked whole.

**Deterministic masking.** ``hash``, ``fake`` and ``partial`` depend only on the value, the plan's key and the rule's *domain*: the
same value in two columns that share a domain becomes the same masked value, so a key and its foreign keys still join. A column's
domain defaults to its own rule; give a key column and its foreign key columns the same ``domain`` to keep them joined.
**NULL stays NULL** for every rule except ``fixed``, so the pattern of missing values is not invented.

**The key is a secret.** It is made for the plan (or given) and is never part of ``to_dict``, the report or an error; only a short
fingerprint of it is, so a repeat copy with the same key can be recognised. Without the key a masked value cannot be recomputed,
but a hash of a guessable value (a small number, a common name) can be guessed by anyone who has the key: keep it out of the
target database, git and logs.

**A masked copy is not anonymisation.** The report says what was done, per column, and which columns were left unmasked; it never
says the data is anonymous.
"""

from __future__ import annotations

import copy
import datetime as _datetime
import decimal
import hashlib
import hmac
import secrets
import threading
import unicodedata
from typing import Any, Iterable, Mapping, Sequence

RULES = ('keep', 'null', 'fixed', 'hash', 'fake', 'shuffle', 'partial')
MAX_FAKE_VALUES = 10000
MAX_HASH_LENGTH = 64
MAX_INTEGER_DIGITS = 18
DEFAULT_DOMAIN = ''
STATEMENT = ('This copy applied the rules listed here. It is not anonymisation: columns marked unmasked were copied as they are, '
             'and values that were masked can still identify a person in combination with other columns or other data.')


class MaskingError(ValueError):
    """A rule or a plan is not valid; the message never contains a value or the key."""


def canonical(value: Any) -> str | None:
    """A stable text for a value, so the same value hashes the same whatever type the engine gave it (5, 5.0 and Decimal('5') agree)."""
    if value is None:
        return None
    if isinstance(value, bool):
        return 'b:1' if value else 'b:0'
    if isinstance(value, int):
        return 'n:%d' % value
    if isinstance(value, (float, decimal.Decimal)):
        number = decimal.Decimal(str(value))
        if not number.is_finite():
            return 's:' + str(value)
        if number == number.to_integral_value():
            return 'n:%d' % number
        return 'n:' + format(number.normalize(), 'f')
    if isinstance(value, (bytes, bytearray, memoryview)):
        return 'x:' + bytes(value).hex()
    if isinstance(value, (_datetime.datetime, _datetime.date, _datetime.time)):
        return 'd:' + value.isoformat()
    return 's:' + unicodedata.normalize('NFC', str(value))


def _rule(raw: Any, where: str) -> dict[str, Any]:
    if isinstance(raw, str):
        raw = {'rule': raw}
    if not isinstance(raw, Mapping) or raw.get('rule') not in RULES:
        raise MaskingError('%s: the rule is one of %s.' % (where, ', '.join(RULES)))
    rule = {key: copy.deepcopy(value) for key, value in raw.items()}
    kind = rule['rule']
    allowed = {'keep': set(), 'null': set(), 'fixed': {'value'}, 'hash': {'length', 'as', 'digits', 'domain'},
               'fake': {'values', 'domain'}, 'shuffle': set(), 'partial': {'keep_first', 'keep_last', 'mask_char', 'domain'}}[kind]
    unknown = set(rule) - {'rule'} - allowed
    if unknown:
        raise MaskingError('%s: a %s rule has no setting %s.' % (where, kind, sorted(unknown)[0]))
    if 'domain' in rule and (not isinstance(rule['domain'], str) or len(rule['domain']) > 100):
        raise MaskingError('%s: the domain is a name of at most 100 characters.' % where)
    if kind == 'fixed' and 'value' not in rule:
        raise MaskingError('%s: a fixed rule needs a value.' % where)
    if kind == 'hash':
        form = rule.setdefault('as', 'hex')
        if form not in ('hex', 'integer'):
            raise MaskingError('%s: a hash is hex or integer.' % where)
        rule.setdefault('length', 16)
        rule.setdefault('digits', 12)
        if not isinstance(rule['length'], int) or isinstance(rule['length'], bool) or not 1 <= rule['length'] <= MAX_HASH_LENGTH:
            raise MaskingError('%s: the hash length is 1 to %d.' % (where, MAX_HASH_LENGTH))
        if not isinstance(rule['digits'], int) or isinstance(rule['digits'], bool) or not 1 <= rule['digits'] <= MAX_INTEGER_DIGITS:
            raise MaskingError('%s: an integer hash has 1 to %d digits.' % (where, MAX_INTEGER_DIGITS))
    if kind == 'fake':
        values = rule.get('values')
        if not isinstance(values, list) or not values or len(values) > MAX_FAKE_VALUES or any(isinstance(v, (dict, list)) for v in values):
            raise MaskingError('%s: a fake rule needs a list of 1 to %d plain values.' % (where, MAX_FAKE_VALUES))
    if kind == 'partial':
        for name, default in (('keep_first', 0), ('keep_last', 0)):
            rule.setdefault(name, default)
            if not isinstance(rule[name], int) or isinstance(rule[name], bool) or not 0 <= rule[name] <= 100:
                raise MaskingError('%s: %s is a number of characters from 0 to 100.' % (where, name))
        rule.setdefault('mask_char', '*')
        if not isinstance(rule['mask_char'], str) or len(rule['mask_char']) != 1:
            raise MaskingError('%s: the mask character is one character.' % where)
    return rule


class MaskingPlan:
    """The rules of one masked copy, with the key and what has been counted while applying it."""

    def __init__(self, rules: Mapping[str, Mapping[str, Any]], *, key: bytes | None = None, nullable: Mapping[str, Mapping[str, bool]] | None = None):
        """``rules`` maps a table (or ``*`` for every table) to its columns' rules. ``nullable`` (optional) says, per table and
        column, whether the column accepts NULL; a ``null`` rule on a column that does not is refused."""
        if not isinstance(rules, Mapping) or not rules:
            raise MaskingError('A masking plan needs rules for at least one table.')
        if key is not None and (not isinstance(key, (bytes, bytearray)) or len(key) < 16):
            raise MaskingError('The key is at least 16 bytes.')
        self._key = bytes(key) if key is not None else secrets.token_bytes(32)
        self._rules: dict[str, dict[str, dict[str, Any]]] = {}
        for table, columns in rules.items():
            if not isinstance(table, str) or not table or not isinstance(columns, Mapping) or not columns:
                raise MaskingError('Each table names its columns and their rules.')
            built = {}
            for column, raw in columns.items():
                if not isinstance(column, str) or not column:
                    raise MaskingError('%s: a column has a name.' % table)
                where = '%s.%s' % (table, column)
                rule = _rule(raw, where)
                if rule['rule'] == 'null' and (nullable or {}).get(table, {}).get(column) is False:
                    raise MaskingError('%s: a null rule on a column that does not accept NULL.' % where)
                built[column] = rule
            self._rules[table] = built
        self._lock = threading.Lock()
        self._stats: dict[tuple[str, str], dict[str, int]] = {}
        self._unmasked: dict[tuple[str, str], int] = {}
        self._rows: dict[str, int] = {}
        self._batches: dict[str, int] = {}

    # -- the plan as data (never the key) ---------------------------------------------------------------------------------
    @property
    def key_fingerprint(self) -> str:
        return hashlib.sha256(b'fingerprint\0' + self._key).hexdigest()[:12]

    def to_dict(self) -> dict[str, Any]:
        return {'schema': 'cdeadmin.masking-plan.v1', 'rules': copy.deepcopy(self._rules), 'key_fingerprint': self.key_fingerprint}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, key: bytes | None = None, nullable=None) -> 'MaskingPlan':
        if not isinstance(data, Mapping) or data.get('schema') != 'cdeadmin.masking-plan.v1':
            raise MaskingError('This is not a masking plan.')
        plan = cls(data.get('rules') or {}, key=key, nullable=nullable)
        if key is not None and data.get('key_fingerprint') not in (None, plan.key_fingerprint):
            raise MaskingError('This key is not the key this plan was made with.')
        return plan

    def rule_for(self, table: str, column: str) -> dict[str, Any] | None:
        return self._rules.get(table, {}).get(column) or self._rules.get('*', {}).get(column)

    # -- masking ----------------------------------------------------------------------------------------------------------
    def _digest(self, rule: Mapping[str, Any], text: str, label: str) -> bytes:
        domain = (rule.get('domain') or DEFAULT_DOMAIN) or '%s:%s' % (rule['rule'], label)
        return hmac.new(self._key, domain.encode('utf-8') + b'\0' + text.encode('utf-8'), hashlib.sha256).digest()

    def mask_value(self, rule: Mapping[str, Any], value: Any, *, label: str = '') -> Any:
        """One value under one rule (``shuffle`` is a batch rule and is not done here). ``label`` names the column for a rule with no
        domain, so two columns without a shared domain do not become each other's masked value."""
        kind = rule['rule']
        if kind == 'keep':
            return value
        if kind == 'fixed':
            return copy.deepcopy(rule['value'])
        if kind == 'null':
            return None
        text = canonical(value)
        if text is None:
            return None
        if kind == 'hash':
            digest = self._digest(rule, text, label)
            if rule['as'] == 'integer':
                return int.from_bytes(digest[:8], 'big') % (10 ** rule['digits'])
            return digest.hex()[:rule['length']]
        if kind == 'fake':
            digest = self._digest(rule, text, label)
            return copy.deepcopy(rule['values'][int.from_bytes(digest[:8], 'big') % len(rule['values'])])
        if kind == 'partial':
            plain = str(value)
            first, last = rule['keep_first'], rule['keep_last']
            if len(plain) <= first + last:
                return rule['mask_char'] * len(plain)
            return plain[:first] + rule['mask_char'] * (len(plain) - first - last) + (plain[len(plain) - last:] if last else '')
        raise MaskingError('Rule %s is applied to a batch, not to one value.' % kind)

    def _shuffle(self, table: str, column: str, values: list[Any], batch: int) -> list[Any]:
        """The non-null values permuted among their positions by a Fisher-Yates driven by the keyed hash (the same batch, key and
        column give the same permutation); NULLs stay where they are."""
        positions = [i for i, v in enumerate(values) if v is not None]
        order = [values[i] for i in positions]
        for index in range(len(order) - 1, 0, -1):
            digest = hmac.new(self._key, ('shuffle\0%s\0%s\0%d\0%d' % (table, column, batch, index)).encode('utf-8'), hashlib.sha256).digest()
            swap = int.from_bytes(digest[:8], 'big') % (index + 1)
            order[index], order[swap] = order[swap], order[index]
        out = list(values)
        for position, value in zip(positions, order):
            out[position] = value
        return out

    def apply_batch(self, table: str, columns: Sequence[str], rows: Iterable[Sequence[Any]]) -> list[list[Any]]:
        """Mask one batch of rows of ``table`` (each row a sequence in the order of ``columns``). Returns new rows."""
        columns = list(columns)
        data = [list(row) for row in rows]
        for row in data:
            if len(row) != len(columns):
                raise MaskingError('%s: a row does not have the %d columns named.' % (table, len(columns)))
        with self._lock:
            batch = self._batches[table] = self._batches.get(table, 0) + 1
            self._rows[table] = self._rows.get(table, 0) + len(data)
        for position, column in enumerate(columns):
            rule = self.rule_for(table, column)
            counts = {'masked': 0, 'kept': 0, 'nulled': 0, 'null_in': 0, 'fixed': 0}
            values = [row[position] for row in data]
            if rule is None:
                with self._lock:
                    self._unmasked[(table, column)] = self._unmasked.get((table, column), 0) + len(values)
                continue
            counts['null_in'] = sum(1 for value in values if value is None)
            if rule['rule'] == 'shuffle':
                result = self._shuffle(table, column, values, batch)
                counts['masked'] = sum(1 for value in values if value is not None)
            else:
                label = '%s.%s' % (table, column) if table != '*' else column
                result = [self.mask_value(rule, value, label=label) for value in values]
                if rule['rule'] == 'keep':
                    counts['kept'] = len(values)
                elif rule['rule'] == 'null':
                    counts['nulled'] = len(values)
                elif rule['rule'] == 'fixed':
                    counts['fixed'] = len(values)
                else:
                    counts['masked'] = sum(1 for value in values if value is not None)
            for row, value in zip(data, result):
                row[position] = value
            with self._lock:
                total = self._stats.setdefault((table, column), {key: 0 for key in counts})
                for key, number in counts.items():
                    total[key] += number
        return data

    # -- the verification report (DD-TD-05) -------------------------------------------------------------------------------
    def report(self, *, source_rows: Mapping[str, int] | None = None, target_rows: Mapping[str, int] | None = None) -> dict[str, Any]:
        """What was done: row counts, per column what rule ran and how many values it changed, kept or nulled, and the columns that
        had no rule. It never says the copy is anonymous."""
        with self._lock:
            tables: dict[str, Any] = {}
            for table in sorted(self._rows):
                tables[table] = {'rows_masked': self._rows[table], 'batches': self._batches[table], 'columns': {}, 'unmasked': []}
            for (table, column), counts in sorted(self._stats.items()):
                rule = self.rule_for(table, column)
                entry = {'rule': rule['rule'], **counts}
                if rule['rule'] == 'shuffle':
                    entry['scope'] = 'within each batch of the copy'
                if rule['rule'] in ('hash', 'fake', 'partial'):
                    entry['deterministic'] = True
                    entry['domain'] = rule.get('domain') or '(this column only)'
                tables[table]['columns'][column] = entry
            for (table, column), count in sorted(self._unmasked.items()):
                tables[table]['unmasked'].append({'column': column, 'values_copied_as_they_are': count})
        for name, rows in (source_rows or {}).items():
            tables.setdefault(name, {'rows_masked': 0, 'batches': 0, 'columns': {}, 'unmasked': []})['source_rows'] = rows
        for name, rows in (target_rows or {}).items():
            tables.setdefault(name, {'rows_masked': 0, 'batches': 0, 'columns': {}, 'unmasked': []})['target_rows'] = rows
        for entry in tables.values():
            if 'source_rows' in entry and 'target_rows' in entry:
                entry['row_counts_match'] = entry['source_rows'] == entry['target_rows']
        unmasked_columns = sum(len(entry['unmasked']) for entry in tables.values())
        return {'schema': 'cdeadmin.masking-report.v1', 'key_fingerprint': self.key_fingerprint, 'tables': tables,
                'unmasked_columns': unmasked_columns, 'uniqueness': 'not checked: a hash or a chosen value can repeat',
                'statement': STATEMENT}
