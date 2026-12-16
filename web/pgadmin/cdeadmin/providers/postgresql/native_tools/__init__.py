##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Native (Python) ports of PostgreSQL client utilities (work queue item 17).

``bin/`` holds standard-library-only launchers that keep the originals' command lines, output and exit
codes: ``pg_controldata``, ``pg_test_timing``, ``pg_test_fsync``, ``pg_archivecleanup``,
``pg_walsummary``, ``pg_checksums``, ``pg_amcheck``, ``pgbench`` (built-in scenarios) and the dry-run part of ``pg_resetwal``, ported from PostgreSQL 18.3 (PostgreSQL Licence; notices are kept in
each file). The host-tool runner starts them exactly as it would a vendor binary, so validation, review,
binding, receipts and cancellation are unchanged and no vendor command-line tool is needed for them.

Source of truth for each port and the tests that hold it to the C program: docs/DATA_ENGINE_MANAGER.md
(DM-EDIT-05) and tools/tests/test_postgresql_native_tools.py.
"""

import os
import sys
from pathlib import Path

NATIVE_TOOLS = ('pg_amcheck', 'pg_controldata', 'pg_test_timing', 'pg_test_fsync', 'pg_archivecleanup', 'pg_walsummary',
                'pg_resetwal', 'pg_checksums', 'pgbench')
#: Ports that only preview: they never write, and the destructive form of the operation runs the vendor tool.
PREVIEW_ONLY = ('pg_resetwal',)
PORTED_FROM = '18.3'
MODES = ('native', 'vendor', 'auto')


def bin_directory():
    return Path(__file__).resolve().parent / 'bin'


def cli_arguments(command):
    """``cmd`` and ``args`` for a background job that runs the native dump, restore or script run (``dump``,
    ``restore``, ``sql``, ``copy``) with the command line the inherited Backup and Restore dialogs build: no vendor
    ``pg_dump``, ``pg_restore`` or ``psql`` is started."""
    if command not in ('dump', 'dumpall', 'restore', 'sql', 'copy', 'psql'):
        raise ValueError('command is dump, dumpall, restore, sql, copy or psql')
    return 'python', [str(bin_directory() / 'pg_native_launcher.py'), command]


def launcher(name):
    """The launcher of a ported tool, or ``None`` when this platform cannot run it (no POSIX launchers)."""
    if name not in NATIVE_TOOLS or os.name != 'posix':
        return None
    path = bin_directory() / name
    return str(path) if path.is_file() and os.access(path, os.X_OK) else None


def resolve_paths(names, vendor_directory, mode='native'):
    """Executable paths for host tools: native launchers for the ported tools, the vendor directory otherwise.

    ``mode`` is ``native`` (ported tools always use our launchers), ``vendor`` (always the vendor directory) or
    ``auto`` (a vendor binary when it exists there, else ours)."""
    if mode not in MODES:
        raise ValueError('host tool mode is native, vendor or auto')
    suffix = '.exe' if os.name == 'nt' else ''
    paths = {}
    for name in names:
        vendor = str(Path(vendor_directory) / (name + suffix)) if vendor_directory else None
        ours = launcher(name)
        if mode == 'vendor' or ours is None:
            paths[name] = vendor
        elif mode == 'native' or vendor is None or not os.path.isfile(vendor):
            paths[name] = ours
        else:
            paths[name] = vendor
    return paths
