##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################

"""Distinguish empty native catalog results from failed observations."""

import re

from pgadmin.cdeadmin.sdk.relational import RelationalClientError
from .error_diagnostics import status_codes

#: A system column that exists only from a Firebird major: below it the column is read as a typed NULL, meaning "this server has no
#: such value", never a guess. Found by running the catalog reader against Firebird 3.0.14 and 4.0.7 (11 December 2026).
COLUMNS_FROM = {
    'RDB$SQL_SECURITY': (4, 'CAST(NULL AS SMALLINT)'),
    'RDB$SYSTEM_PRIVILEGES': (4, 'CAST(NULL AS CHAR(8) CHARACTER SET OCTETS)'),
    'MON$CRYPT_STATE': (4, 'CAST(NULL AS SMALLINT)'),
    'RDB$CONDITION_SOURCE': (5, 'CAST(NULL AS BLOB SUB_TYPE TEXT)'),
    'MON$GUID': (4, 'CAST(NULL AS CHAR(38))'),
    'MON$FILE_ID': (4, 'CAST(NULL AS VARCHAR(255))'),
    'MON$NEXT_ATTACHMENT': (4, 'CAST(NULL AS BIGINT)'),
    'MON$NEXT_STATEMENT': (4, 'CAST(NULL AS BIGINT)'),
}
#: A whole expression that reads a table which exists only from a Firebird major (a table in the default publication, on a server with
#: no publications, is simply not published).
EXPRESSIONS_FROM = (
    (re.compile(r"CASE WHEN EXISTS\(SELECT 1 FROM RDB\$PUBLICATION_TABLES P WHERE P\.RDB\$PUBLICATION_NAME = 'RDB\$DEFAULT' AND "
                r"P\.RDB\$TABLE_NAME = R\.RDB\$RELATION_NAME\) THEN 1 ELSE 0 END"), 4, 'CAST(0 AS SMALLINT)'),
)
#: Catalog sections whose tables or context variables exist only from a Firebird major (publications, effective configuration, ...).
SECTIONS_FROM = {
    'publication objects': 4, 'publication memberships': 4, 'effective configuration': 4,
    'session time zone': 4, 'database replica mode': 4, 'external connection pool': 4,
}
_COLUMN = re.compile(r'(?:\b[A-Z]\.)?(' + '|'.join(re.escape(name) for name in COLUMNS_FROM) + r')\b')


def adapt(source, major):
    """The statement as the given Firebird major can run it (``major`` ``None`` leaves it unchanged)."""
    if major is None:
        return source
    for pattern, first, replacement in EXPRESSIONS_FROM:
        if major < first:
            source = pattern.sub(replacement, source)
    return _COLUMN.sub(lambda found: COLUMNS_FROM[found.group(1)][1] if major < COLUMNS_FROM[found.group(1)][0] else found.group(0), source)


class CatalogReader:
    def __init__(self, cursor, materialize, major=None):
        self.cursor = cursor
        self.materialize = materialize
        self.major = major
        self.observations = []

    def rows(self, source, section, *, required=True):
        observation = {
            'section': section, 'required_for_structural_catalog': required,
            'visibility': 'current_attachment',
        }
        if self.major is not None and self.major < SECTIONS_FROM.get(section, 0):
            observation.update(available=True, applicable=False, row_count=0,
                               reason=f'Firebird {self.major} has no {section}; it exists from Firebird {SECTIONS_FROM[section]}')
            self.observations.append(observation)
            return []
        try:
            self.cursor.execute(adapt(source, self.major))
            rows = [tuple(self.materialize(value) for value in row)
                    for row in self.cursor.fetchall()]
        except Exception as error:
            codes = status_codes(error)
            message = f'Firebird {section} catalog observation failed'
            observation.update(available=False, row_count=None,
                               error_type=type(error).__name__,
                               native_status_codes=list(codes),
                               message=message)
            self.observations.append(observation)
            if required:
                suffix = ('; Firebird status codes: ' + ', '.join(
                    str(code) for code in codes)) if codes else ''
                raise RelationalClientError(message + suffix) from None
            return []
        observation.update(available=True, row_count=len(rows))
        self.observations.append(observation)
        return rows

    @property
    def warnings(self):
        return [item['message'] + '. Missing entries are unknown, not absent.'
                for item in self.observations if not item['available']]
