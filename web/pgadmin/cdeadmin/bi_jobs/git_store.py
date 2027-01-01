##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Git history of jobs (docs/ANALYTICS_JOB_MODEL.md, section 8).

A job's SBN file is committed to a repository so that Git, not the file, holds its history.  Settings come from three scopes - the
application default, a project's setting and a project's override - and the most specific scope wins per key; there is no per-job
setting.  Everything here is **local**: it runs ``git`` with a short allow-list of local subcommands, never ``push``, ``pull``, ``fetch`` or
``clone``, with repository hooks switched off and with no prompt for credentials.  Publishing a repository is a separate, deliberate act
that is not part of this module.  A configured repository must already exist; only the managed default repositories are created.

The operations that do reach another repository - clone, pull, push - are a separate, tiny set (``NETWORK``) that only ever runs when a
user asks.  They accept an ``https://`` address or the full path of a repository folder and nothing else (no ``ssh``, ``git``, ``file`` or
``ext::`` transport), ignore the user's and the system's Git configuration, never rewrite history (pull is fast-forward only, push is
never forced) and never put a credential in a command line, a file or the repository: a saved credential reaches Git only through a
prompt answer from a throw-away helper that answers for the one expected host.
"""

from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlsplit

from .datasource import reject_credentials
from .errors import BIJobError

SCOPES = ('application', 'project', 'project_override')
DEFAULTS = {'enabled': False, 'repository': '', 'branch': 'main', 'directory': 'jobs', 'commit_on_status': True, 'remote': ''}
#: The only ``git`` subcommands this module runs: all are local, none contacts another repository.
ALLOWED = frozenset({'init', 'rev-parse', 'symbolic-ref', 'add', 'status', 'commit', 'log', 'cat-file'})
#: The only subcommands that reach another repository; each runs only on a user's request.
NETWORK = frozenset({'clone', 'pull', 'push', 'ls-remote'})
_HOST = re.compile(r'^[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?$')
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
    if 'remote' in raw:
        out['remote'] = validate_remote(raw['remote'], must_exist=False)['url'] if str(raw['remote'] or '').strip() else ''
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


def job_path(settings: Mapping, job_id: str, repository: str | Path | None = None) -> str:
    """The file of a job inside the repository: stable for the job's life, whatever it is renamed.

    A job first committed before the notation was renamed keeps its ``.ddn`` file, and with it its history.
    """
    if not re.fullmatch(r'[A-Za-z0-9-]{8,64}', str(job_id)):
        raise BIJobError('the job has no usable identity', path='job')
    directory = settings.get('directory') or ''
    name = f'{directory}/{job_id}' if directory else str(job_id)
    return name + ('.ddn' if repository and (Path(repository) / f'{name}.ddn').is_file() else '.sbnd')


def _git(repo: Path, *args: str, check: bool = True, config: Mapping[str, str] | None = None, binary: bool = False) -> subprocess.CompletedProcess:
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
        done = subprocess.run(command, capture_output=True, text=not binary, timeout=_TIMEOUT, env=env, check=False)
    except FileNotFoundError:
        raise BIJobError('git is not installed on this machine', path='git')
    except subprocess.TimeoutExpired:
        raise BIJobError('git did not answer in time', path='git')
    if check and done.returncode != 0:
        said = done.stderr if done.stderr else done.stdout
        said = said.decode('utf-8', 'replace') if isinstance(said, bytes) else said
        raise BIJobError(f'git {args[0]} failed: {said.strip()[:300]}', path='git')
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
    name = re.sub(r'[<>\n\r]', '', author)[:80] or 'ScratchBird Studio'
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


_COMMIT = re.compile(r'^[0-9a-f]{7,40}$')


def read_at(root: Path, rel: str, commit: str) -> bytes:
    """The job file exactly as it was at ``commit``.  Only a commit that changed this very file can be read back."""
    commit = str(commit or '').strip().lower()
    if not _COMMIT.match(commit):
        raise BIJobError('the commit is not valid', path='git.commit')
    changed = _git(root, 'log', '--format=%H', '--max-count=500', '--', rel, check=False).stdout.split()
    full = next((h for h in changed if h.startswith(commit)), None)
    if full is None:
        raise BIJobError('that commit did not change this job', path='git.commit')
    return _git(root, 'cat-file', 'blob', f'{full}:{rel}', binary=True).stdout


def safe_name(text: str) -> str:
    """A short name made of letters, digits and dashes, for the managed repository folders."""
    return re.sub(r'[^A-Za-z0-9]+', '-', str(text)).strip('-').lower()[:60] or 'default'


def managed_repository(root: Path | str, project_ref: str | None, user_id: Any) -> Path:
    """The repository kept by the product itself when the settings name none: one per project, or a personal one for a job without a project."""
    return Path(root) / (f'project-{safe_name(project_ref)}' if project_ref else f'user-{safe_name(user_id)}')



# ---- remote repositories --------------------------------------------------------------------------------------------------
def validate_remote(value: Any, *, must_exist: bool = True) -> dict:
    """A remote as ``{kind, url, host}``: an ``https://`` address, or the full path of a repository folder (``host`` is ``None``).

    Anything else - ``http``, ``ssh``, ``git``, ``file``, ``ext::`` and friends - is refused, as is an address with a user or password in it
    (credentials are never part of an address) and one that could be read as an option.
    """
    url = str(value or '').strip()
    if not url or len(url) > 2048 or url.startswith('-') or any(ord(c) < 32 or ord(c) == 127 for c in url):
        raise BIJobError('the remote is empty, too long or has characters that are not allowed', path='git.remote')
    if url.lower().startswith('https://'):
        if any(c.isspace() for c in url):
            raise BIJobError('the https address must not contain spaces', path='git.remote')
        parts = urlsplit(url)
        host = (parts.hostname or '').lower()
        if parts.username or parts.password or '@' in parts.netloc:
            raise BIJobError('an address must not contain a user or password; save the credential instead', path='git.remote')
        if not _HOST.match(host) or parts.fragment or parts.query or not parts.path.strip('/'):
            raise BIJobError('the https address is not valid (it needs a host and a repository path)', path='git.remote')
        try:
            port = parts.port
        except ValueError:
            raise BIJobError('the port in the address is not valid', path='git.remote')
        return {'kind': 'https', 'url': f'https://{host}{":" + str(port) if port else ""}{parts.path}', 'host': host}
    if os.path.isabs(url):                      # a folder on this machine or a shared drive: it can never name a transport
        if must_exist and not Path(url).is_dir():
            raise BIJobError(f'the repository folder {url} does not exist', path='git.remote')
        return {'kind': 'local', 'url': url, 'host': None}
    raise BIJobError('the remote must be an https:// address or the full path of a repository folder', path='git.remote')


_ASKPASS = """#!/bin/sh
# Answers Git's credential prompts from the environment of this one command, and only for the host it was started for.
case "$1" in
  *"$SR_GIT_HOST"*) ;;
  *) exit 1 ;;
esac
case "$1" in
  Username*|*sername*) printf '%s\\n' "$SR_GIT_USERNAME" ;;
  *) printf '%s\\n' "$SR_GIT_SECRET" ;;
esac
"""


def _net(cwd: Path, remote: Mapping, *args: str, credential: Mapping | None = None, timeout: int = 120, identity: str | None = None) -> subprocess.CompletedProcess:
    """Run one allow-listed network command for a user's request.

    The user's and the system's Git configuration are ignored; only the protocol this remote needs is allowed; credential helpers are
    switched off; and a credential is offered only through a throw-away prompt helper that answers for the remote's host alone.
    """
    if not args or args[0] not in NETWORK:
        raise BIJobError(f'git {args[0] if args else ""} is not a permitted operation', path='git')
    protocol = {'https': 'protocol.https.allow=always', 'local': 'protocol.file.allow=always'}[remote['kind']]
    options = ['-c', f'core.hooksPath={os.devnull}', '-c', 'protocol.allow=never', '-c', protocol, '-c', 'http.followRedirects=false',
               '-c', 'credential.helper=', '-c', 'transfer.fsckObjects=true', '-c', 'core.fsmonitor=false', '-c', 'core.sshCommand=false']
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_OPTIONAL_LOCKS='0', LC_ALL='C', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ASKPASS='', SSH_ASKPASS='', GIT_PROTOCOL_FROM_USER='1')
    if identity:                                 # who a commit this command may make is by (the structure repositories merge; nothing else here commits)
        who = re.sub(r'[<>\r\n]', '', identity)[:80] or 'ScratchBird Studio'
        env.update(GIT_AUTHOR_NAME=who, GIT_COMMITTER_NAME=who, GIT_AUTHOR_EMAIL='scratchrobin@localhost', GIT_COMMITTER_EMAIL='scratchrobin@localhost')
    for name in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE', 'GIT_SSH', 'GIT_SSH_COMMAND', 'GIT_PROXY_COMMAND', 'GIT_EXEC_PATH'):
        env.pop(name, None)
    helper_dir = None
    try:
        if credential and remote['kind'] == 'https':
            if os.name == 'nt':
                raise BIJobError('saved credentials for remote Git operations are not available on this platform yet', path='git.credentials')
            helper_dir = tempfile.mkdtemp(prefix='sr-askpass-')
            helper = Path(helper_dir) / 'askpass.sh'
            helper.write_text(_ASKPASS)
            helper.chmod(stat.S_IRWXU)
            env.update(GIT_ASKPASS=str(helper), SR_GIT_HOST=remote['host'], SR_GIT_USERNAME=credential.get('username') or 'git',
                       SR_GIT_SECRET=credential['secret'])
        try:
            done = subprocess.run(['git', *options, *args], cwd=str(cwd), capture_output=True, text=True, timeout=timeout, env=env, check=False)
        except FileNotFoundError:
            raise BIJobError('git is not installed on this machine', path='git')
        except subprocess.TimeoutExpired:
            raise BIJobError('the remote did not answer in time', path='git')
    finally:
        if helper_dir:
            shutil.rmtree(helper_dir, ignore_errors=True)
    if done.returncode != 0:
        detail = (done.stderr or done.stdout).strip()
        secret = (credential or {}).get('secret')
        if secret:
            detail = detail.replace(secret, '***')
        raw = '\n'.join(x for x in (done.stderr, done.stdout) if x).replace(secret, '***') if secret else '\n'.join(x for x in (done.stderr, done.stdout) if x)
        detail = ' '.join(line for line in detail.splitlines() if not line.startswith('hint:'))
        error = BIJobError(f'git {args[0]} failed: {detail[:400]}', path='git')
        error.raw = raw                      # Git's own words, for recognising what went wrong; the user sees ``detail`` without its advice
        raise error
    return done


def clone(remote: Mapping, destination: str | Path, branch: str, *, credential: Mapping | None = None) -> dict:
    """Clone ``remote`` (one branch) into an empty or new folder; returns the folder and the commit it is at."""
    dest = Path(destination)
    if not dest.is_absolute():
        raise BIJobError('choose the full path of the folder to clone into', path='git.repository')
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise BIJobError(f'{dest} already exists and is not empty', path='git.repository')
    dest.parent.mkdir(parents=True, exist_ok=True)
    _net(dest.parent, remote, 'clone', '--template=', '--single-branch', '--branch', branch, '--origin', 'origin', '--', remote['url'], str(dest),
         credential=credential)
    root = ensure_repository(dest, branch, create=False)
    return {'repository': str(root), 'branch': branch, 'commit': _git(root, 'rev-parse', 'HEAD', check=False).stdout.strip() or None}


def pull(root: Path, remote: Mapping, branch: str, *, credential: Mapping | None = None) -> dict:
    """Bring ``branch`` up to the remote's, only by fast-forward: it never merges, rebases or overwrites local work."""
    before = _git(root, 'rev-parse', 'HEAD', check=False).stdout.strip() or None
    try:
        _net(root, remote, 'pull', '--ff-only', '--no-rebase', '--no-edit', '--no-recurse-submodules', '--', remote['url'], branch, credential=credential)
    except BIJobError as exc:
        if re.search(r'fast-forward|diverging', getattr(exc, 'raw', str(exc)), re.I):
            raise BIJobError('both this repository and the remote have new commits, and ScratchBird Studio never merges or rewrites history for you; '
                             'bring the remote\'s changes in with Git yourself, or push from a fresh clone', path='git') from None
        raise
    after = _git(root, 'rev-parse', 'HEAD', check=False).stdout.strip() or None
    return {'state': 'current' if before == after else 'updated', 'before': before, 'after': after, 'branch': branch}


def push(root: Path, remote: Mapping, branch: str, *, credential: Mapping | None = None) -> dict:
    """Send ``branch`` to the remote's branch of the same name.  Never forced: a remote that moved on is refused, and the user pulls first."""
    try:
        done = _net(root, remote, 'push', '--porcelain', '--no-follow-tags', '--', remote['url'], f'{branch}:refs/heads/{branch}', credential=credential)
    except BIJobError as exc:
        if re.search(r'rejected|non-fast-forward|fetch first|stale info', getattr(exc, 'raw', str(exc))):
            raise BIJobError('the remote has commits you do not have; pull first, then push', path='git') from None
        raise
    flags = {line.split('\t')[0].strip() for line in done.stdout.splitlines() if '\t' in line}
    return {'state': 'current' if flags and flags <= {'='} else 'pushed', 'branch': branch}
