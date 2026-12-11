##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What "passed" means for a test restore (DM-D20): the same objects, and the same number of rows in every table, as the database now."""

from __future__ import annotations

#: The record keeps a short account; the count of all differences is always given.
SHOWN = 20


def compare(objects_now, objects_copy, rows_now, rows_copy):
    """``objects_*`` are (kind, name) pairs; ``rows_*`` map a table name to its row count, ``None`` when it could not be counted."""
    now, copy = set(objects_now), set(objects_copy)
    differences = [f'{kind} {name}: not in the restored copy' for kind, name in sorted(now - copy)]
    differences += [f'{kind} {name}: only in the restored copy' for kind, name in sorted(copy - now)]
    shared = sorted(set(rows_now) & set(rows_copy))
    for name in shared:
        if rows_now[name] is None or rows_copy[name] is None:
            differences.append(f'table {name}: rows could not be counted')
        elif rows_now[name] != rows_copy[name]:
            differences.append(f'table {name}: {rows_now[name]} rows now, {rows_copy[name]} restored')
    return {'matched': not differences, 'objects_compared': len(now | copy), 'tables_compared': len(shared),
            'difference_count': len(differences), 'differences': differences[:SHOWN]}
