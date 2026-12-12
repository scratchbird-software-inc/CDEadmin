##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The DuckDB versions that have their own qualification evidence (owner direction, 11 December 2026).

DuckDB runs in-process, so the only version a user meets is the library Robin ships. ``REFERENCE`` is the version the dialect and metrics
contracts are built from; ``TESTED`` are older versions whose tests stay mandatory until their project support ends (1.5: 1 March 2027). A
guard that used to say "exactly 1.5.2" asks :func:`tracked` instead, so a version nobody has qualified still fails closed.

Admission by project support is decided separately (``providers/version_policy.py``); a version can be admitted without being tracked, and
is then refused by the guards that depend on catalogs extracted from a specific release.
"""

#: The version the contracts are built from; 2.0.1 since 12 December 2026 (docs/DATA_ENGINE_MANAGER.md, DM-D23).
REFERENCE = '2.0.1'
TESTED = ('1.5.2',)
TRACKED = (REFERENCE, *TESTED)


def bare(version):
    """``'v2.0.1'`` and ``'2.0.1'`` are the same version."""
    return str(version or '').strip().removeprefix('v')


def tracked(version):
    return bare(version) in TRACKED


def tag(version):
    """The ``vX.Y.Z`` form DuckDB uses in extension repository paths and ``PRAGMA version``."""
    return 'v' + bare(version)


def major(version):
    text = bare(version).split('.')[0]
    return int(text) if text.isdigit() else None


def statement_type(statement):
    """The Python client's StatementType for a parsed statement, or ``None`` when it has no member for it.

    DuckDB 2.0 parses statements such as ``UPDATE EXTENSIONS`` whose type the 2.0.1 Python client cannot name (``.type`` raises ValueError and
    ``.expected_result_type`` raises an internal error), so callers must treat "unnamed" as an ordinary non-row-returning statement.
    """
    try:
        return statement.type
    except ValueError:
        return None


def returns_rows(statement):
    import duckdb
    try:
        return duckdb.ExpectedResultType.QUERY_RESULT in statement.expected_result_type
    except (ValueError, duckdb.InternalException):
        return False


def running():
    """The version of the DuckDB library this process loaded."""
    import duckdb
    return bare(duckdb.__version__)
