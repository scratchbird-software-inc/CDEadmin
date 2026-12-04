##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Is this statement read-only? (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.4, owner decision 7.)

The risk class of an AI query is **assigned by the host from the statement**, never taken from a provider's
words. A statement is ``read_only`` only when it is one single statement of a narrow, well understood shape; anything
else is a ``mutation`` or ``unknown`` and needs approval (risk R4 or higher). The default is the safe direction: an
engine-specific statement this module cannot read completely is treated as a mutation.

What was established about the host's own parsers (read on 4 December 2026): there is **no full per-engine grammar
parser on the host that classifies statements**. The editors' language tools frame statements and read comments and
strings with each engine's own quoting rules (``data_studio/language_tools.py``, "native lexical", explicitly not full
grammar), and Business Intelligence has a conservative read-only check for saved questions (``bi/sqltext.py``). This
module combines the two: the engine-aware framing must find exactly one statement, and the strict read-only check must
pass on it. Because the two lexers could disagree about what is code, anything that makes them disagree is refused
outright (backslashes, conditional comments such as ``/*! ... */``, dollar and ``q'...'`` quoting, control characters).

**This decides how much human approval a statement needs; it is not an access limit.** Owner decision, 4 December
2026: a connection's rights are exactly those of the account it logs in with, and the limits live on the server and
database, not in the tool. A SELECT can still call a function that writes, and it will run with the account's rights.
"""

from __future__ import annotations

import re
from typing import Any

from pgadmin.cdeadmin.bi.models import BIError
from pgadmin.cdeadmin.bi.sqltext import assert_read_only_select, significant, tokenize
from pgadmin.cdeadmin.data_studio.language_tools import LanguageToolError, analyze

#: Language profiles for which a read-only classification is possible at all. Others are always ``unknown``.
CLASSIFIABLE = frozenset({
    'postgresql-sql', 'mysql-sql', 'mariadb-sql', 'sqlite-sql', 'duckdb-sql', 'firebird-sql', 'cockroachdb-sql', 'ysql',
    'tidb-sql', 'vitess-sql', 'dolt-sql',
})
MAX_SOURCE_BYTES = 256 * 1024

_REFUSED_TEXT = (
    (re.compile(r'\\'), 'a backslash (its meaning depends on the session mode)'),
    (re.compile(r'/\*\s*[!+]|/\*M!'), 'a conditional comment or optimizer hint (it can hold executable code)'),
    (re.compile(r'\$[A-Za-z_]*\$'), 'dollar quoting'),
    (re.compile(r"(?i)\bq'"), "q'...' quoting"),
    (re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]'), 'a control character'),
)
# Statement words and what they mean for the risk class. R5 is destructive, structural or security-changing.
_STRUCTURAL = frozenset({'create', 'drop', 'alter', 'truncate', 'grant', 'revoke', 'rename', 'attach', 'detach', 'vacuum',
                         'reindex', 'install', 'load', 'checkpoint', 'comment', 'reassign', 'cluster', 'refresh'})
_MUTATING = frozenset({'insert', 'update', 'delete', 'merge', 'replace', 'upsert', 'call', 'exec', 'execute', 'copy', 'set',
                       'begin', 'commit', 'rollback', 'savepoint', 'use', 'lock', 'pragma', 'import', 'export', 'do',
                       'handler', 'prepare', 'deallocate', 'discard', 'listen', 'notify', 'unlisten'})
# Read functions that reach outside the database (files, other servers); the BI list covers the rest.
_EXTRA_DENIED_PREFIXES = ('read_', 'dblink', 'postgres_', 'sqlite_scan', 'mysql_scan', 'parquet_', 'iceberg_', 'delta_')


def _first_word(source: str) -> str:
    for token in significant(tokenize(source)):
        if token.kind == 'word':
            return token.text.lower()
        if token.kind == 'punct' and token.text == '(':
            continue
        break
    return ''


def _result(classification: str, reason: str, risk: str, count: int, verb: str) -> dict[str, Any]:
    return {'classification': classification, 'reason': reason, 'risk': risk, 'statementCount': count, 'verb': verb}


def _risk_of(statement: str, verb: str) -> str:
    if verb in _STRUCTURAL:
        return 'R5'
    words = [t.text.lower() for t in significant(tokenize(statement)) if t.kind == 'word']
    if verb in ('update', 'delete') and 'where' not in words:
        return 'R5'                                            # every row: the destructive reading of a data change
    return 'R4'


def classify(source: Any, language_profile: str, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """The class and risk of ``source`` for an engine's language profile.

    ``settings`` carries the observed session modes the language tools ask for (``ansi_quotes``,
    ``no_backslash_escapes``); without them a MySQL-family statement that needs them is ``unknown``."""
    if not isinstance(source, str) or not source.strip():
        return _result('unknown', 'There is no statement.', 'R4', 0, '')
    if len(source.encode('utf-8')) > MAX_SOURCE_BYTES:
        return _result('unknown', 'The statement is too large to classify.', 'R4', 0, '')
    if language_profile not in CLASSIFIABLE:
        return _result('unknown', 'No read-only classification exists for the language %s.' % language_profile, 'R4', 0, '')
    try:
        framed = analyze(source, language_profile, settings=settings)
    except LanguageToolError as error:
        return _result('unknown', str(error), 'R4', 0, '')
    statements = framed['statements']
    if framed['diagnostics']:
        return _result('unknown', 'The statement could not be framed for this engine: %s' % framed['diagnostics'][0]['message'],
                       'R4', len(statements), '')
    if not statements:
        return _result('unknown', 'There is no statement.', 'R4', 0, '')
    # The worst statement decides. Verbs are read from the engine-framed statement text.
    worst, worst_verb, worst_risk = None, '', 'R4'
    for item in statements:
        text = item['source']
        verb = _first_word(text)
        risk = _risk_of(text, verb)
        if worst is None or risk > worst_risk:
            worst, worst_verb, worst_risk = item, verb, risk
        if verb in _STRUCTURAL or verb in _MUTATING:
            return _result('mutation', 'The statement is a %s, not a read.' % verb.upper(), _risk_of(text, verb),
                           len(statements), verb)
    if len(statements) != 1:
        return _result('mutation', 'More than one statement runs as a script, which is not a read.', worst_risk,
                       len(statements), worst_verb)
    text = statements[0]['source']
    for pattern, what in _REFUSED_TEXT:
        if pattern.search(text):
            return _result('unknown', 'The statement contains %s, so it cannot be classified safely.' % what, 'R4', 1,
                           worst_verb)
    try:
        assert_read_only_select(text)
    except BIError as error:
        return _result('mutation' if worst_verb in ('select', 'with') else 'unknown',
                       str(error).replace('saved questions', 'an AI query'), 'R4', 1, worst_verb)
    # A file-reading or foreign-scan function called by name (the BI check has the engine-neutral list).
    tokens = significant(tokenize(text))
    for position, token in enumerate(tokens[:-1]):
        if token.kind == 'word' and tokens[position + 1].text == '(' and token.text.lower().startswith(_EXTRA_DENIED_PREFIXES):
            return _result('mutation', 'The call %s() reads outside the database.' % token.text, 'R4', 1, worst_verb)
    return _result('read_only', 'One SELECT with no write, lock, file or session side effect.', 'R1', 1, worst_verb)
