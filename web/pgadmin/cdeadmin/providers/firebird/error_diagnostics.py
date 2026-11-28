##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################

"""Bounded native status codes without SQL or message arguments."""

import re


def execution_identity(error):
    """Admit bounded numeric codes and five-character ASCII SQLSTATE only."""
    result = []
    for attribute in ('errno', 'sqlstate'):
        try:
            value = getattr(error, attribute, None)
        except Exception:
            continue
        if attribute == 'errno':
            valid = type(value) is int and -2147483648 <= value <= 2147483647
        else:
            valid = (type(value) is str and
                     re.fullmatch(r'[0-9A-Z]{5}', value) is not None)
        if valid:
            result.append(f'{attribute}={value}')
    return result


def diagnostic_flag(error, attribute):
    """Only an explicit bool True is an affirmative provider observation."""
    try:
        return getattr(error, attribute, False) is True
    except Exception:
        return False


def status_codes(error, attribute='gds_codes'):
    try:
        values = getattr(error, attribute, ())
    except Exception:
        return ()
    if type(values) not in (tuple, list) or len(values) > 32:
        return ()
    if any(type(value) is not int or not 0 < value <= 2147483647
           for value in values):
        return ()
    return tuple(values)


# What the common Firebird status codes mean, from Firebird's own fixed message texts (they carry no statement text,
# unlike the full native message, which can echo SQL, names or values and is therefore not shown).
STATUS_CODE_MEANINGS = {
    335544569: 'Dynamic SQL error',
    335544436: 'SQL error',
    335544634: 'Token unknown: the SQL has a word or symbol where it is not allowed (text in a string needs single '
               'quotes)',
    335544578: 'Column unknown',
    335544580: 'Table unknown',
    335544665: 'Violation of a PRIMARY or UNIQUE key constraint',
    335544466: 'Violation of a FOREIGN KEY constraint',
    335544347: 'Validation error for a column (NOT NULL or CHECK)',
    335544351: 'Unsuccessful metadata update',
    335544345: 'Lock conflict on a no-wait transaction',
    335544721: 'Network error',
}


def describe_codes(codes):
    """Fixed readable meanings for the admitted codes, in order, without repeats; unknown codes are only listed."""
    meanings = []
    for code in codes:
        meaning = STATUS_CODE_MEANINGS.get(code)
        if meaning and meaning not in meanings:
            meanings.append(meaning)
    if not codes:
        return ''
    text = 'Firebird status codes ' + ', '.join(str(code) for code in codes)
    return text + (': ' + '; '.join(meanings) if meanings else '') + '.'
