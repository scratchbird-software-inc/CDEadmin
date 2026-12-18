"""Owner/target/dialect scoped SQL history in the application configuration DB.

Records describe host requests, never native transaction finality. No parameter
values, query results or connection credentials enter this repository.
"""
from dataclasses import dataclass
import json
import re
import time
import uuid

from sqlalchemy import select, func, delete
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

DEFAULT_POLICY = {'capture_source': False, 'retention_days': 30, 'max_records': 500}
SENSITIVE = re.compile(r'\b(?:PASSWORD|SECRET|TOKEN)\b', re.IGNORECASE)
FIREBIRD_CREDENTIAL_SOURCE = re.compile(r'\b(?:CONNECT|CREATE\s+DATABASE|ALTER\s+USER|CREATE\s+USER)\b', re.IGNORECASE)
POSTGRESQL_CREDENTIAL_URI = re.compile(r'\bpostgres(?:ql)?://[^\s/]*@', re.IGNORECASE)
MYSQL_CREDENTIAL_URI = re.compile(r'\bmysql(?:x)?://[^\s/]*@', re.IGNORECASE)
MARIADB_CREDENTIAL_URI = re.compile(r'\b(?:mariadb|mysql(?:x)?)://[^\s/]*@', re.IGNORECASE)
MARIADB_AUTHENTICATION = re.compile(r'\bIDENTIFIED\s+(?:BY|WITH|VIA)\b', re.IGNORECASE)
MYSQL_AUTHENTICATION = re.compile(r'\bIDENTIFIED\s+(?:BY|WITH)\b', re.IGNORECASE)
DUCKDB_ATTACH = re.compile(r'\bATTACH\b', re.IGNORECASE)
SQLITE_ATTACH = re.compile(r'\bATTACH\b', re.IGNORECASE)


class HistoryError(ValueError):
    pass


@dataclass(frozen=True)
class HistoryScope:
    owner: int
    server: int
    target: str
    dialect: int | str
    engine: str = 'firebird'

    @property
    def key(self):
        return 'scratchrobin:' + self.engine + '-history:v1:' + json.dumps([self.target, self.dialect], separators=(',', ':'))


def policy(value):
    if not isinstance(value, dict) or set(value) != set(DEFAULT_POLICY):
        raise HistoryError('History policy requires source capture, retention days and record limit')
    if type(value['capture_source']) is not bool:
        raise HistoryError('Source capture must be boolean')
    for key, maximum in [('retention_days', 365), ('max_records', 1000)]:
        if type(value[key]) is not int or not 1 <= value[key] <= maximum:
            raise HistoryError(f'{key} must be between 1 and {maximum}')
    return dict(value)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def decode(value):
    return json.loads(value.decode('utf-8') if isinstance(value, bytes) else value)


class QueryHistory:
    def __init__(self, engine, model, clock=time.time):
        self.engine, self.model, self.clock = engine, model, clock

    def _filters(self, scope):
        return (self.model.uid == scope.owner, self.model.sid == scope.server,
                self.model.dbname == scope.key)

    def _run(self, scope, callback):
        if (type(scope.owner) is not int or type(scope.server) is not int or
                scope.owner < 1 or scope.server < 1 or not isinstance(scope.target, str) or
                not 1 <= len(scope.target) <= 256 or not (
                    scope.engine == 'firebird' and type(scope.dialect) is int and scope.dialect in (1, 2, 3) or
                    scope.engine == 'postgresql' and scope.dialect == 'postgresql-sql' or
                    scope.engine == 'mysql' and scope.dialect == 'mysql-sql' or
                    scope.engine == 'mariadb' and scope.dialect == 'mariadb-sql' or
                    scope.engine == 'duckdb' and scope.dialect == 'duckdb-sql' or
                    scope.engine == 'sqlite' and scope.dialect == 'sqlite-sql')):
            raise HistoryError('History requires an authorized owner, server, database target and SQL dialect')
        # A separate SQLAlchemy session must never commit unrelated application
        # work. Retry only configuration-store contention, never native SQL.
        for attempt in range(3):
            with Session(self.engine) as session:
                try:
                    result = callback(session)
                    session.commit()
                    return result
                except (IntegrityError, OperationalError) as error:
                    session.rollback()
                    if attempt == 2:
                        raise HistoryError('SQL history storage is unavailable (' + type(error).__name__ + ')') from None

    def _policy(self, session, scope):
        row = session.scalars(select(self.model).where(*self._filters(scope), self.model.srno == 0)).first()
        return policy(decode(row.query_info)['policy']) if row else dict(DEFAULT_POLICY)

    def _entries(self, session, scope, selected_policy):
        rows = list(session.scalars(select(self.model).where(*self._filters(scope), self.model.srno > 0)
                                    .order_by(self.model.srno.desc())))
        admitted = []
        cutoff = self.clock() - selected_policy['retention_days'] * 86400
        for row in rows:
            entry = decode(row.query_info)
            if entry['created_at'] < cutoff or len(admitted) >= selected_policy['max_records']:
                session.delete(row)
            else:
                admitted.append((row, entry))
        return admitted

    def configure(self, scope, values):
        selected = policy(values)
        def save(session):
            row = session.scalars(select(self.model).where(*self._filters(scope), self.model.srno == 0)).first()
            if row is None:
                row = self.model(uid=scope.owner, sid=scope.server, dbname=scope.key, srno=0,
                                 last_updated_flag='N', query_info=encode({'policy': selected}))
                session.add(row)
            else:
                row.query_info = encode({'policy': selected})
            self._entries(session, scope, selected)
            return selected
        return self._run(scope, save)

    def read(self, scope, search=''):
        if not isinstance(search, str) or len(search) > 512:
            raise HistoryError('History search must be text of at most 512 characters')
        def load(session):
            selected = self._policy(session, scope)
            entries = [entry for _row, entry in self._entries(session, scope, selected)]
            return {'policy': selected, 'total_retained': len(entries),
                    'entries': [entry for entry in entries if search.casefold() in (entry.get('source') or '').casefold()],
                    'scope': {'database_target_id': scope.target, **(
                        {'engine_id': scope.engine, 'language_profile': scope.dialect} if scope.engine in {'postgresql', 'mysql', 'mariadb', 'duckdb', 'sqlite'}
                        else {'client_sql_dialect': scope.dialect})}}
        return self._run(scope, load)

    def clear(self, scope):
        def remove(session):
            count = session.execute(delete(self.model).where(*self._filters(scope), self.model.srno > 0)).rowcount
            return {'removed': count}
        return self._run(scope, remove)

    def record(self, scope, source, *, sensitive=False, kind='statement'):
        if not isinstance(source, str) or type(sensitive) is not bool or kind not in ('statement', 'script', 'script-prepared'):
            raise HistoryError('Invalid SQL history request')
        identity = str(uuid.uuid4())
        def save(session):
            selected = self._policy(session, scope)
            entries = self._entries(session, scope, selected)
            if not selected['capture_source']:
                return {'recorded': False, 'reason': 'Source capture disabled'}
            if (sensitive or SENSITIVE.search(source) or
                    (scope.engine == 'firebird' and FIREBIRD_CREDENTIAL_SOURCE.search(source)) or
                    (scope.engine == 'postgresql' and POSTGRESQL_CREDENTIAL_URI.search(source)) or
                    (scope.engine == 'mysql' and (
                        MYSQL_CREDENTIAL_URI.search(source) or MYSQL_AUTHENTICATION.search(source))) or
                    (scope.engine == 'mariadb' and (
                        MARIADB_CREDENTIAL_URI.search(source) or MARIADB_AUTHENTICATION.search(source))) or
                    (scope.engine == 'duckdb' and DUCKDB_ATTACH.search(source)) or
                    (scope.engine == 'sqlite' and SQLITE_ATTACH.search(source))):
                reason = 'Sensitive source omitted'
            elif len(source.encode('utf-8')) > 65536:
                reason = 'Source exceeds 64 KiB'
            else:
                reason = None
            # The stable event ID also makes configuration-store retries safe
            # if a commit reply was lost. It is not a native execution token.
            if any(entry['entry_id'] == identity for _row, entry in entries):
                return {'recorded': True, 'entry_id': identity}
            latest = session.scalar(select(func.max(self.model.srno)).where(*self._filters(scope))) or 0
            if latest >= 2147483646:
                raise HistoryError('History sequence exhausted; clear this history scope')
            entry = {'entry_id': identity, 'created_at': self.clock(),
                     'source': None if reason else source, 'source_omitted_reason': reason,
                     'request_state': 'submitted', 'kind': kind}
            session.add(self.model(uid=scope.owner, sid=scope.server, dbname=scope.key, srno=latest + 1,
                                   query_info=encode(entry), last_updated_flag='N'))
            session.flush()
            self._entries(session, scope, selected)
            return {'recorded': True, 'entry_id': identity, 'source_omitted_reason': reason}
        return self._run(scope, save)

    FINISH_FIELDS = {'status': ('ok', 'error', 'cancelled'), 'elapsed_ms': None, 'rows': None, 'rows_affected': None,
                     'statements': None}

    def finish(self, scope, entry_id, **fields):
        """What the editor observed when the request ended: ``status`` (ok, error, cancelled), ``elapsed_ms``, ``rows`` returned, ``rows_affected`` (the
        driver's count for a statement that returns none; HIS-05) and ``statements``. Never SQL text, parameters or results."""
        if set(fields) - set(self.FINISH_FIELDS):
            raise HistoryError('Unknown SQL history outcome field')
        if 'status' in fields and fields['status'] not in self.FINISH_FIELDS['status']:
            raise HistoryError('History outcome must be ok, error or cancelled')
        for key in ('elapsed_ms', 'rows', 'rows_affected', 'statements'):
            if key in fields and (type(fields[key]) not in (int, float) or fields[key] < 0):
                raise HistoryError(key + ' must be a non-negative number')
        def update(session):
            for row, entry in self._entries(session, scope, self._policy(session, scope)):
                if entry['entry_id'] == entry_id:
                    entry.update(fields)
                    row.query_info = encode(entry)
                    return True
            return False
        return self._run(scope, update)

    def remove(self, scope, entry_id):
        def drop(session):
            for row, entry in self._entries(session, scope, self._policy(session, scope)):
                if entry['entry_id'] == entry_id:
                    session.delete(row)
                    return True
            return False
        return self._run(scope, drop)

    def observation(self, scope, entry_id, state):
        if state not in ('accepted', 'request-error', 'prepared', 'preparation-rejected'):
            raise HistoryError('History state is a host request observation')
        def update(session):
            for row, entry in self._entries(session, scope, self._policy(session, scope)):
                if entry['entry_id'] == entry_id:
                    entry['request_state'] = state
                    row.query_info = encode(entry)
                    return True
            return False
        return self._run(scope, update)


def repository():
    from pgadmin.model import QueryHistoryModel, db
    return QueryHistory(db.engine, QueryHistoryModel)
