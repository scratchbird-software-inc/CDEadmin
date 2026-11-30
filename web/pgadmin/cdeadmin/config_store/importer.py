# SPDX-License-Identifier: PostgreSQL
"""One-time import of an existing SQLite ``cdeadmin.db`` into a Firebird store.

The source is opened read-only and never changed.  Rows keep their ids.  The
source must already be at the head migration revision, so its columns match
the models; an older store is upgraded by the application first.  Values go
through the same SQLAlchemy table definitions on both sides, so JSON,
boolean and date columns are converted by their types, not by hand.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import Boolean, Integer, String, Text, create_engine, func, inspect, select, text

from .baseline import create_baseline, head_revision, current_revision

BATCH = 500


class ImportRefused(RuntimeError):
    """The source or target cannot be imported (nothing was written)."""


@dataclass
class ImportReport:
    revision: str
    copied: dict[str, int] = field(default_factory=dict)
    missing_in_source: list[str] = field(default_factory=list)
    extra_in_source: list[str] = field(default_factory=list)
    dropped_columns: dict[str, list[str]] = field(default_factory=dict)
    #: (table, column) -> rows whose NULL was replaced because the model forbids NULL
    repaired: dict[tuple[str, str], int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return sum(self.copied.values())


def _read_only_engine(path: Path):
    return create_engine(f'sqlite:///file:{path.as_posix()}?mode=ro&uri=true')


def _fill_for(column):
    """The value that replaces NULL in a column the model declares NOT NULL."""
    default = column.default
    if default is not None and getattr(default, 'is_scalar', False):
        return default.arg
    if column.server_default is not None:
        text_value = str(getattr(column.server_default.arg, 'text', column.server_default.arg)).strip("'\" ")
        if isinstance(column.type, Boolean):
            return text_value.lower() in ('1', 'true')
        if isinstance(column.type, Integer):
            return int(text_value)
        return text_value
    if isinstance(column.type, Boolean):
        return False
    if isinstance(column.type, Integer):
        return 0
    if isinstance(column.type, (String, Text)):
        return ''
    return None


def import_sqlite_store(source: str | Path, target_engine, metadata) -> ImportReport:
    source = Path(source)
    if not source.is_file():
        raise ImportRefused(f'No SQLite store at {source}.')
    src = _read_only_engine(source)
    try:
        src_tables = set(inspect(src).get_table_names())
        if 'alembic_version' not in src_tables:
            raise ImportRefused('The source has no migration revision; it is not a configuration store.')
        revision = current_revision(src)
        head = head_revision()
        if revision != head:
            raise ImportRefused(
                f'The source is at revision {revision}, the application at {head}. '
                'Start the application on the SQLite store once so it upgrades, then import.')
        # create_baseline refuses a target that already has tables
        create_baseline(target_engine, metadata)
        report = ImportReport(revision=head)
        model_names = {t.name for t in metadata.sorted_tables}
        report.missing_in_source = sorted(model_names - src_tables)
        report.extra_in_source = sorted(src_tables - model_names - {'alembic_version'})
        src_inspector = inspect(src)
        for table in metadata.sorted_tables:
            if table.name not in src_tables:
                continue
            src_columns = {c['name'] for c in src_inspector.get_columns(table.name)}
            names = [c.name for c in table.columns if c.name in src_columns]
            dropped = sorted(src_columns - {c.name for c in table.columns})
            if dropped:
                report.dropped_columns[table.name] = dropped
            count = 0
            with src.connect() as read, target_engine.connect() as write:
                result = read.execute(select(*[table.c[n] for n in names]))
                while True:
                    rows = result.fetchmany(BATCH)
                    if not rows:
                        break
                    records = []
                    for row in rows:
                        record = dict(zip(names, row))
                        for name in names:
                            column = table.c[name]
                            if record[name] is None and not column.nullable \
                                    and not column.primary_key:
                                fill = _fill_for(column)
                                if fill is not None:
                                    record[name] = fill
                                    key = (table.name, name)
                                    report.repaired[key] = report.repaired.get(key, 0) + 1
                        records.append(record)
                    write.execute(table.insert(), records)
                    count += len(rows)
                write.commit()
            if count:
                report.copied[table.name] = count
        _restart_identities(target_engine, metadata)
        _verify(src, target_engine, metadata, report)
        return report
    finally:
        src.dispose()


def _restart_identities(engine, metadata) -> None:
    """Let new rows continue after the highest imported id."""
    with engine.connect() as connection:
        # stored names keep their case: a quoted reserved word such as "user"
        # is lower case, every other name is upper case
        identity = {(str(r[0]).strip().lower(), str(r[1]).strip().lower()): (str(r[0]).strip(), str(r[1]).strip())
                    for r in connection.execute(text(
                        'SELECT RDB$RELATION_NAME, RDB$FIELD_NAME FROM RDB$RELATION_FIELDS '
                        'WHERE RDB$IDENTITY_TYPE IS NOT NULL'))}
        for table in metadata.sorted_tables:
            keys = list(table.primary_key.columns)
            if len(keys) != 1 or not isinstance(keys[0].type, Integer):
                continue
            column = keys[0]
            stored = identity.get((table.name.lower(), column.name.lower()))
            if stored is None:
                continue
            top = connection.execute(select(func.max(column))).scalar()
            if not top:
                continue
            cursor = connection.connection.cursor()   # the driver cannot count DDL rows
            cursor.execute(f'ALTER TABLE "{stored[0]}" ALTER COLUMN "{stored[1]}" '
                           f'RESTART WITH {int(top) + 1}')
            cursor.close()
        connection.commit()


def _verify(src, target_engine, metadata, report: ImportReport) -> None:
    with src.connect() as a, target_engine.connect() as b:
        for table in metadata.sorted_tables:
            if table.name in report.missing_in_source:
                continue
            expected = a.execute(select(func.count()).select_from(table)).scalar()
            found = b.execute(select(func.count()).select_from(table)).scalar()
            if expected != found:
                raise ImportRefused(
                    f'{table.name}: {expected} rows in the source, {found} imported.')


def import_into_new_store(source: str | Path, target: str | Path) -> ImportReport:
    """Import into a new Firebird file; a failed import leaves no target file."""
    import pgadmin.model  # noqa: F401  (registers every table)
    from pgadmin.model import db

    from .firebird_dialect import config_store_url

    target = Path(target)
    if target.exists():
        raise ImportRefused(f'{target} already exists; the import writes a new store only.')
    engine = create_engine(config_store_url(target))
    try:
        report = import_sqlite_store(source, engine, db.metadata)
        engine.dispose()
        from .firebird_dialect import make_synchronous
        make_synchronous(target)
        return report
    except BaseException:
        engine.dispose()
        target.unlink(missing_ok=True)
        raise
    finally:
        engine.dispose()


if __name__ == '__main__':   # python -m pgadmin.cdeadmin.config_store.importer SOURCE TARGET
    import sys

    if len(sys.argv) != 3:
        sys.exit('usage: importer SOURCE.db TARGET.fdb')
    result = import_into_new_store(sys.argv[1], sys.argv[2])
    print(f'revision {result.revision}: {result.total} rows in {len(result.copied)} tables')
    for table, n in sorted(result.copied.items()):
        print(f'  {table}: {n}')
    for (table, column), n in sorted(result.repaired.items()):
        print(f'  repaired NULL in {table}.{column}: {n} row(s)')
    if result.missing_in_source:
        print('  not in source:', ', '.join(result.missing_in_source))
    if result.extra_in_source:
        print('  source only (not imported):', ', '.join(result.extra_in_source))
    for table, cols in result.dropped_columns.items():
        print(f'  columns not imported from {table}:', ', '.join(cols))
