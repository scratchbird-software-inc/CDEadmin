"""In-process replacement for the vendor `pg_basebackup` and `pg_verifybackup` in physical-backup jobs.

`NativePhysicalTools` keeps the interface of `PhysicalTools` so the job layer's receipts, state machine and
reconciliation keep their shape: results carry `return_code`, `process_observation` and an executable
identity.  The identity is the SHA-256 of the native modules that ran, and the "process" observation is
confirmed clean because nothing outlives the call (the WAL thread is joined before it returns).
`pg_combinebackup` and the other host tools still use the vendor executables.
"""
import hashlib
import threading
import time
from pathlib import Path

from .continuity import PhysicalTools
from .pg_native_basebackup import BackupError, base_backup
from .pg_native_verifybackup import VerifyError, verify_backup
from .pg_replication import ReplicationError

NATIVE = ('pg_basebackup', 'pg_verifybackup')
_MODULES = ('pg_native_basebackup', 'pg_native_verifybackup', 'pg_replication', 'pg_tar_stream', 'pg_wal_reader', 'pg_crc32c')
_identity_hash = None


def native_sha256():
    global _identity_hash
    if _identity_hash is None:
        digest = hashlib.sha256()
        for name in _MODULES:
            digest.update((Path(__file__).parent / (name + '.py')).read_bytes())
        _identity_hash = digest.hexdigest()
    return _identity_hash


class _Deadline:
    """`is_set()` is true when the caller cancelled or the time limit passed."""

    def __init__(self, signal, seconds):
        self.signal = signal
        self.limit = None if seconds is None else time.monotonic() + seconds
        self.timed_out = False

    def is_set(self):
        if self.signal is not None and self.signal.is_set():
            return True
        if self.limit is not None and time.monotonic() > self.limit:
            self.timed_out = True
            return True
        return False


class NativePhysicalTools(PhysicalTools):
    def identify(self, name, workspace):
        if name in NATIVE:
            return {'available': True, 'version': 'native PostgreSQL 18 replication protocol', 'native': True,
                    'executable_sha256': native_sha256(), 'reason': None}
        return super().identify(name, workspace)

    def _result(self, code, started, deadline, message='', **extra):
        cancelled = bool(deadline.signal is not None and deadline.signal.is_set())
        return {'executable_id': 'native', 'executable_sha256': native_sha256(),
                'execution_host': {'kind': 'application-host'}, 'return_code': code, 'stdout': '', 'stderr': message,
                'stdout_truncated': False, 'stderr_truncated': False,
                'process_observation': {'return_code': code, 'cleanup_confirmed': True, 'cancel_requested': cancelled,
                                        'timed_out': deadline.timed_out, 'native': True,
                                        'elapsed_seconds': round(time.monotonic() - started, 3)},
                'remote_finality_inferred': False, 'local_process_observation_only': True, **extra}

    def base_backup(self, workspace, parameters, options, destination, *, tablespaces=(), incremental_manifest=None,
                    timeout=3600, progress=None, cancel_signal=None):
        started = time.monotonic()
        deadline = _Deadline(cancel_signal, timeout)
        try:
            receipt = base_backup(parameters, destination, options, tablespaces=tablespaces,
                                  incremental_manifest=incremental_manifest, on_progress=progress, cancel_signal=deadline,
                                  keep_on_error=True)
        except (BackupError, ReplicationError, OSError) as error:
            return self._result(1, started, deadline, str(error)[:1500], native_backup_error=type(error).__name__)
        return self._result(0, started, deadline, native_receipt=receipt)

    def verify(self, workspace, backup, *, format='plain', parse_wal=True, timeout=3600, progress=None, cancel_signal=None):
        if format not in {'plain', 'tar'} or type(parse_wal) is not bool:
            from .continuity import ContinuityError
            raise ContinuityError('Invalid native backup verification scope')
        started = time.monotonic()
        deadline = _Deadline(cancel_signal, timeout)
        scope = {'files': True, 'wal': parse_wal}
        try:
            report = verify_backup(backup, format=format, parse_wal=parse_wal, on_progress=progress, cancel_signal=deadline)
        except VerifyError as error:
            return self._result(1, started, deadline, str(error), verification_scope=scope)
        problems = report['problems']
        text = 'backup successfully verified' if report['ok'] else '; '.join(item['message'] + ' (' + item['file'] + ')' for item in problems[:20])
        return self._result(0 if report['ok'] else 1, started, deadline, text, verification_scope=scope,
                            native_verification={key: value for key, value in report.items() if key != 'problems'},
                            native_problems=problems[:200])
