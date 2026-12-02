##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Git history of jobs (docs/BI_JOB_MODEL.md, section 8).

A job's DDN file is committed to a repository so that Git, not the file, holds its history.  Settings come from three scopes - the
application default, a project's setting and a project's override - and the most specific scope wins per key; there is no per-job
setting.  Everything here is **local**: it runs ``git`` with a short allow-list of local subcommands, never ``push``, ``pull``, ``fetch`` or
``clone``, with repository hooks switched off and with no prompt for credentials.  Publishing a repository is a separate, deliberate act
that is not part of this module.  A configured repository must already exist; only the managed default repositories are created.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any, Mapping

from .datasource import reject_credentials
from .errors import BIJobError

SCOPES = ('application', 'project', 'project_override')
DEFAULTS = {'enabled': False, 'repository': '', 'branch': 'main', 'directory': 'jobs', 'commit_on_status': True}
#: The only ``git`` subcommands this module runs: all are local, none contacts another repository.
ALLOWED = frozenset({'init', 'rev-parse', 'symbolic-ref', 'add', 'status', 'commit', 'log'})
_BRANCH = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$')
_TIMEOUT = 30


def normalize_settings(raw: Mapping) -> dict:
    """Validate the settings of one scope; only the keys given are returned, so a scope overrides only what it sets."""
    if not isinstance(raw, Mapping):
        raise BIJobError('git settings must be an object', path='git')
    reject_credentials(raw, 'git')
    unknown = sorted(set(raw) - set(DEFAULTS))
    if unknown:
        raise BIJobError(f'unknown git setting: {", ".join(unknown)}', path='git')
    out: dict[str, Any] = {}
    for key in ('enabled', 'commit_on_status'):
        if key in raw:
            if not isinstance(raw[key], bool):
                raise BIJobError(f'{key} must be true or false', path=f'git.{key}')
            out[key] = raw[key]
    if 'repository' in raw:
        repo = str(raw['repository'] or '').strip()
        if repo and (not os.path.isabs(repo) or '\x00' in repo or len(repo) > 1024):
            raise BIJobError('the repository must be an absolute folder path (empty uses the managed repository)', path='git.repository')
        out['repository'] = repo
    if 'branch' in raw:
        branch = str(raw['branch'] or '').strip()
        if not _BRANCH.match(branch) or '..' in branch or branch.endswith(('/', '.lock')):
            raise BIJobError('the branch name is not valid', path='git.branch')
        out['branch'] = branch
    if 'directory' in raw:
        directory = str(raw['directory'] or '').strip().strip('/')
        parts = directory.split('/') if directory else []
        if os.path.isabs(directory) or any(p in ('', '.', '..', '.git') or '\\' in p or '\x00' in p for p in parts) or len(directory) > 200:
            raise BIJobError('the directory must be a relative folder inside the repository', path='git.directory')
        out['directory'] = directory
    return out


def resolve(*layers: Mapping | None) -> dict:
    """The effective settings: defaults, then the application, the project and the project override, each overriding the keys it sets."""
    out = dict(DEFAULTS)
    for layer in layers:
        out.update({k: v for k, v in (layer or {}).items() if k in DEFAULTS})
    return out


def job_path(settings: Mapping, job_id: str) -> str:
    """The file of a job inside the repository: stable for the job's life, whatever it is renamed."""
    if not re.fullmatch(r'[A-Za-z0-9-]{8,64}', str(job_id)):
        raise BIJobError('the job has no usable identity', path='job')
    directory = settings.get('directory') or ''
    return f'{directory}/{job_id}.ddn' if directory else f'{job_id}.ddn'


def _git(repo: Path, *args: str, check: bool = True, config: Mapping[str, str] | None = None) -> subprocess.CompletedProcess:
    """Run one allow-listed local git command in ``repo``: no shell, no hooks, no credential prompt.

    ``config`` sets one-off options for this command only (the commit author); the subcommand checked against the allow-list is ``args[0]``.
    """
    if not args or args[0] not in ALLOWED:
        raise BIJobError(f'git {args[0] if args else ""} is not a permitted operation', path='git')
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_ASKPASS='', GIT_OPTIONAL_LOCKS='0', LC_ALL='C')
    for name in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):          # an inherited location must never redirect the commit
        env.pop(name, None)
    options = [x for k, v in {'core.hooksPath': os.devnull, **(config or {})}.items() for x in ('-c', f'{k}={v}')]
    command = ['git', '-C', str(repo), *options, *args]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=_TIMEOUT, env=env, check=False)
    except FileNotFoundError:
        raise BIJobError('git is not installed on this machine', path='git')
    except subprocess.TimeoutExpired:
        raise BIJobError('git did not answer in time', path='git')
    if check and done.returncode != 0:
        raise BIJobError(f'git {args[0]} failed: {(done.stderr or done.stdout).strip()[:300]}', path='git')
    return done


def ensure_repository(path: str | Path, branch: str, *, create: bool) -> Path:
    """The repository at ``path``.

    A configured repository (``create`` false) must already exist and be a repository of its own.  A managed one (``create`` true) is
    made on first use, even inside another repository's folder: it is the product's own folder and gets its own ``.git``.
    """
    root = Path(path)
    if create and not root.exists():
        root.mkdir(parents=True)
    if not root.is_dir():
        raise BIJobError(f'the repository folder {root} does not exist', path='git.repository')
    if create and not (root / '.git').exists():
        _git(root, 'init', '--initial-branch', branch)
    top = _git(root, 'rev-parse', '--show-toplevel', check=False)
    if top.returncode != 0:
        raise BIJobError(f'{root} is not a Git repository', path='git.repository')
    if Path(top.stdout.strip()).resolve() != root.resolve():
        raise BIJobError(f'{root} is inside another repository; choose the folder of the repository itself', path='git.repository')
    current = _git(root, 'symbolic-ref', '--short', '-q', 'HEAD', check=False).stdout.strip()
    if current and current != branch:
        raise BIJobError(f'the repository is on branch {current}, but the settings say {branch}', path='git.branch')
    return root


def commit_file(root: Path, rel: str, data: bytes, *, subject: str, trailers: Mapping[str, str], author: str) -> dict:
    """Write ``data`` at ``rel`` inside ``root`` and commit that one path.  Nothing else of the repository is touched or committed."""
    target = (root / rel).resolve()
    if root.resolve() not in target.parents:
        raise BIJobError('the job file path escapes the repository', path='git.directory')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    _git(root, 'add', '--', rel)
    if not _git(root, 'status', '--porcelain', '--', rel).stdout.strip():
        head = _git(root, 'rev-parse', 'HEAD', check=False)
        return {'state': 'unchanged', 'commit': head.stdout.strip() or None, 'path': rel}
    message = subject.replace('\n', ' ').replace('\r', ' ')[:200] + '\n\n' + ''.join(
        f'{k}: {str(v).replace(chr(10), " ")}\n' for k, v in trailers.items())
    name = re.sub(r'[<>\n\r]', '', author)[:80] or 'ScratchRobin'
    _git(root, 'commit', '--no-verify', '-m', message, '--', rel, config={'user.name': name, 'user.email': 'scratchrobin@localhost'})
    return {'state': 'committed', 'commit': _git(root, 'rev-parse', 'HEAD').stdout.strip(), 'path': rel}


def history(root: Path, rel: str, limit: int = 50) -> list[dict]:
    """The commits that changed a job file, newest first, with the job's status and revision read from each commit's trailers."""
    done = _git(root, 'log', f'--max-count={max(1, min(int(limit), 200))}', '--format=%H%x1f%aI%x1f%an%x1f%s%x1f%b%x1e', '--', rel, check=False)
    if done.returncode != 0:
        return []
    out = []
    for record in done.stdout.split('\x1e'):
        fields = record.strip('\n').split('\x1f')
        if len(fields) < 5 or not fields[0].strip():
            continue
        trailers = dict(m.groups() for m in re.finditer(r'^([A-Za-z-]+): (.*)$', fields[4], re.M))
        out.append({'commit': fields[0].strip(), 'at': fields[1], 'author': fields[2], 'subject': fields[3], 'status': trailers.get('Job-Status', ''),
                    'revision': trailers.get('Job-Revision', ''), 'approved_by': trailers.get('Approved-By', '')})
    return out


def safe_name(text: str) -> str:
    """A short name made of letters, digits and dashes, for the managed repository folders."""
    return re.sub(r'[^A-Za-z0-9]+', '-', str(text)).strip('-').lower()[:60] or 'default'


def managed_repository(root: Path | str, project_ref: str | None, user_id: Any) -> Path:
    """The repository kept by the product itself when the settings name none: one per project, or a personal one for a job without a project."""
    return Path(root) / (f'project-{safe_name(project_ref)}' if project_ref else f'user-{safe_name(user_id)}')

