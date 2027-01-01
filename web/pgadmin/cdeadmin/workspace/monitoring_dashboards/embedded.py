##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The dashboards of the engines that open a file: DuckDB and SQLite."""

from .panels import at, fresh, panel

LABELS = {'duckdb': 'DuckDB', 'sqlite': 'SQLite'}
SIZE = 'native formatted size'
# For each engine: panel, title, the group of the sample, and its rows (label, field, unit).
GROUPS = {
    'duckdb': (
        ('storage', 'Native file storage and memory', (
            ('Database size', 'database_size', SIZE), ('Block size', 'block_size', 'bytes'), ('Total blocks', 'total_blocks', ''),
            ('Used blocks', 'used_blocks', ''), ('Free blocks', 'free_blocks', ''), ('Memory used', 'memory_usage', SIZE),
            ('Memory limit', 'memory_limit', SIZE), ('Database', 'database_name', ''))),
        ('database', 'Native database state', (('Read only', 'read_only', ''), ('Encrypted', 'encrypted', ''), ('Cipher', 'cipher', ''))),
        ('extensions', 'Extensions on collector attachment', (('Available', 'available', ''), ('Installed', 'installed', ''), ('Loaded', 'loaded', '')))),
    'sqlite': (
        ('storage', 'Native file storage', (
            ('Page size', 'page_size_bytes', 'bytes'), ('Page count', 'page_count', 'pages'), ('Free-list pages', 'freelist_pages', 'pages'),
            ('Logical size', 'logical_size_bytes', 'bytes'), ('Free space', 'free_space_bytes', 'bytes'),
            ('Main file size', 'file_size_bytes', 'bytes; excludes sidecars'))),
        ('database', 'Native database state', (
            ('Journal mode', 'journal_mode', ''), ('Schema version', 'schema_version', ''), ('User version', 'user_version', ''),
            ('Read-only route', 'read_only_route', ''))))}


def sample_of(snapshot, scope=None):
    """A collector of these engines always reads a file, so a server has no sample of its own."""
    last = at(snapshot, 'samples', -1)
    return last if (fresh(snapshot) and at(last, 'status') == 'available' and last.get('scope') == 'database' and
                    at(last, 'transaction_refresh', 'status') == 'completed') else None


def dashboard(snapshot, scope, engine):
    last, sample = at(snapshot, 'samples', -1), sample_of(snapshot)
    panels = [panel('availability', f'{LABELS[engine]} file and collector', [
        ('Collector', at(snapshot, 'state')), ('Probe', at(last, 'status')), ('Freshness', 'Current' if sample else 'No current observation'),
        ('Heartbeat', at(snapshot, 'heartbeat', 'status') or 'Disabled'), ('Sample age', at(snapshot, 'sample_age_seconds'), 'seconds'),
        ('Observed at', at(last, 'ended_at')), ('History', 'Volatile process window'), ('Native database', at(sample, 'identity', 'database_name')),
        ('Registered file target', at(sample, 'identity', 'target_id'))])]
    if scope == 'server':
        found = at(snapshot, 'databases') or []
        return panels + [panel('registrations', 'Registered files', [
            ('Registered files', len(found)), ('Collecting files', sum(at(item, 'snapshot', 'state') == 'collecting' for item in found)),
            ('Identity basis', 'File registrations; no remote server counters are inferred')])]
    for name, title, rows in GROUPS[engine]:
        panels.append(panel(name, title, [(label, at(sample, 'groups', name, 'rows', 0, key), unit) for label, key, unit in rows]))
    return panels + [panel('limitations', 'Native observation limits', [
        ('Other sessions', 'Temporary objects and session settings are not globally visible'),
        ('Server counters', 'No remote server load or global user-session metrics')])]
