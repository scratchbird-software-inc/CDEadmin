##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Database structure as files, and local Git for them (docs/DATA_DEVELOPER.md DD-GIT-01, 06; DD-D3, DD-D6).

``layout`` turns a Schema Comparison snapshot into one SQL file per object, in the engine's own SQL, in folders by schema and kind, so a person can read and
review them: ``structure/<schema>/<kind>/<name>.sql``. A manifest (``structure/.robin/structure.json``) records the engine, the snapshot revision, every file with its
hash and what could not be written (and why). The content has no timestamp, so two exports of an unchanged database are identical and Git shows only real change.

Git here is **local only**: ``init``, ``add``, ``commit``, ``status``, ``log``, ``diff``, ``branch``, ``switch``, ``tag`` and reading a file at a commit, with
repository hooks off, no prompt, no shell and every name checked (nothing that starts with a dash, no ``..``). Push and pull (DD-GIT-07) and the resolution of conflicts they can leave (DD-D27) are at the end of this file.
Writing the structure replaces only the ``structure`` folder of the repository, never anything else in it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

FOLDER = 'structure'
MANIFEST = FOLDER + '/.robin/structure.json'
MIGRATIONS = 'migrations'
ALLOWED = frozenset({'init', 'rev-parse', 'symbolic-ref', 'add', 'status', 'commit', 'log', 'diff', 'branch', 'switch', 'tag', 'cat-file', 'show', 'ls-files', 'ls-tree', 'merge'})
_REF = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$')
_COMMIT = re.compile(r'^[0-9a-f]{7,40}$')
_SAFE = re.compile(r'[A-Za-z0-9_ .-]')
_TIMEOUT = 30


class SourceControlRefused(ValueError):
    """A request Studio will not carry out; the message is written to be shown."""


# ---- the files ---------------------------------------------------------------------------------------------------------------

def encode(part: str) -> str:
    """A name made safe as one file or folder name: letters, digits, underscore, space, dash and an inner dot stay; every other character, a leading dot and a trailing dot become ``%XX`` (so it can be read back)."""
    text = ''.join(c if _SAFE.fullmatch(c) else ''.join('%%%02X' % b for b in c.encode('utf-8')) for c in str(part)).strip(' ')
    if not text:
        return '%00'
    return ('%2E' + text[1:]) if text[0] == '.' else text.rstrip('.') + ('%2E' * (len(text) - len(text.rstrip('.'))))


def layout(engine: str, value: dict) -> dict:
    """``{'files': [{path, content, kind, name, sha256}], 'skipped': [{kind, name, reason}], 'manifest': {...}}`` from a snapshot ``value``."""
    files, skipped, used = [], [], {}
    for item in sorted(value.get('objects') or [], key=lambda o: (o.get('kind', ''), o.get('qualifiedName', ''), o.get('id', ''))):
        native = item.get('native') if isinstance(item.get('native'), dict) else {}
        parts = [str(p) for p in (native.get('path') or str(item.get('qualifiedName') or '').split('.')) if str(p) != '']
        kind, name = str(item.get('kind') or 'object'), '.'.join(parts)
        if native.get('stated_with_column') or native.get('stated_with_table') or (native.get('backs_constraint') and not native.get('ddl')):
            skipped.append({'kind': kind, 'name': name, 'reason': 'It is written with its table or column.'})
            continue
        ddl = native.get('ddl') if isinstance(native.get('ddl'), str) and native.get('ddl').strip() else None
        if ddl is None:
            skipped.append({'kind': kind, 'name': name, 'reason': 'The catalog capture holds no definition for it.'})
            continue
        schema = encode(parts[0]) if len(parts) >= 2 else '_'
        rest = encode('.'.join(parts[1:] if len(parts) >= 2 else parts) or item.get('displayName') or item['id'])
        rel = '%s/%s/%s/%s.sql' % (FOLDER, schema, encode(kind), rest)
        if rel.lower() in used:                                     # names that differ only by case must not share a file on a case-insensitive disk
            rel = rel[:-4] + '~' + hashlib.sha256(name.encode('utf-8')).hexdigest()[:6] + '.sql'
        used[rel.lower()] = True
        text = ddl.strip().rstrip(';') + ';\n'
        if native.get('ddl_written'):
            text = '-- Written from the catalog\'s column facts; storage options and ownership may be missing.\n' + text
        files.append({'path': rel, 'parts': parts, 'content': text, 'kind': kind, 'name': name, 'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest()})
    manifest = {'format': 'cdeadmin.structure-files.v1', 'engine': engine, 'revision': value.get('revision', ''),
                'files': [{k: f[k] for k in ('path', 'kind', 'name', 'sha256')} for f in files], 'not_written': skipped}
    return {'files': files, 'skipped': skipped, 'manifest': manifest}


def write_structure(root: Path, built: dict) -> int:
    """Replace the repository's ``structure`` folder with these files and the manifest. Nothing outside that folder is touched. Returns the number of files."""
    root = Path(root).resolve()
    target = (root / FOLDER).resolve()
    if target.parent != root:
        raise SourceControlRefused('The structure folder is not inside the repository.')
    if target.exists():
        shutil.rmtree(target)
    for item in built['files']:
        path = (root / item['path']).resolve()
        if target not in path.parents:
            raise SourceControlRefused('A file would be written outside the structure folder.')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(item['content'], encoding='utf-8', newline='\n')
    manifest = root / MANIFEST
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(built['manifest'], indent=2, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    return len(built['files'])


# ---- local Git ---------------------------------------------------------------------------------------------------------------

def ref(value, what='name') -> str:
    text = str(value or '').strip()
    if not _REF.match(text) or '..' in text or text.endswith(('/', '.lock', '.')) or '//' in text or '@{' in text:
        raise SourceControlRefused('That %s is not valid: use letters, digits, dot, dash, underscore and slash, starting with a letter or digit.' % what)
    return text


def git(repo: Path, *args: str, check: bool = True, config=None) -> subprocess.CompletedProcess:
    if not args or args[0] not in ALLOWED:
        raise SourceControlRefused('That Git operation is not permitted here.')
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_ASKPASS='', GIT_OPTIONAL_LOCKS='0', LC_ALL='C')
    for name in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE'):
        env.pop(name, None)
    options = [x for k, v in {'core.hooksPath': os.devnull, 'core.quotepath': 'false', **(config or {})}.items() for x in ('-c', '%s=%s' % (k, v))]
    try:
        done = subprocess.run(['git', '-C', str(repo), *options, *args], capture_output=True, text=True, timeout=_TIMEOUT, env=env, check=False)
    except FileNotFoundError:
        raise SourceControlRefused('Git is not installed on this machine.') from None
    except subprocess.TimeoutExpired:
        raise SourceControlRefused('Git did not answer in time.') from None
    if check and done.returncode != 0:
        raise SourceControlRefused('Git %s failed: %s' % (args[0], (done.stderr or done.stdout).strip()[:300]))
    return done


def repository(root: Path | str, name: str, *, create: bool = True, branch: str = 'main') -> Path:
    """The managed repository ``name`` under ``root``: made on first use with its own ``.git``."""
    folder = Path(root) / re.sub(r'[^A-Za-z0-9]+', '-', str(name)).strip('-').lower()[:60]
    if not folder.name:
        raise SourceControlRefused('Give the repository a name.')
    if not folder.exists():
        if not create:
            raise SourceControlRefused('There is no such repository.')
        folder.mkdir(parents=True)
    if not (folder / '.git').exists():
        if not create:
            raise SourceControlRefused('There is no such repository.')
        git(folder, 'init', '--initial-branch', ref(branch, 'branch'))
    return folder


def repositories(root: Path | str) -> list:
    base = Path(root)
    return sorted(p.name for p in base.iterdir() if (p / '.git').exists()) if base.is_dir() else []


def current_branch(repo: Path) -> str:
    return git(repo, 'symbolic-ref', '--short', '-q', 'HEAD', check=False).stdout.strip()


def status(repo: Path) -> dict:
    """The branch, the commit it is at and the paths that differ from it: ``{'branch', 'head', 'changes': [{state, path}]}``."""
    head = git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).stdout.strip() or None
    changes = []
    for line in git(repo, 'status', '--porcelain=v1', '--untracked-files=all').stdout.splitlines():
        if len(line) > 3:
            changes.append({'state': {'M': 'changed', 'A': 'added', 'D': 'removed', '?': 'new', 'R': 'renamed'}.get(line[:2].strip()[:1] or line[1], 'changed'), 'path': line[3:]})
    return {'branch': current_branch(repo), 'head': head, 'changes': changes[:2000], 'changes_total': len(changes)}


def commit(repo: Path, message: str, author: str, folder: str = FOLDER) -> dict:
    """Commit what is in the ``structure`` folder (added, changed and removed files alike), or in ``migrations``."""
    if folder not in (FOLDER, MIGRATIONS, 'seed'):
        raise SourceControlRefused('That folder is not one Studio commits.')
    git(repo, 'add', '-A', '--', folder)
    if not git(repo, 'status', '--porcelain', '--', folder).stdout.strip():
        return {'state': 'unchanged', 'commit': git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).stdout.strip() or None}
    subject = re.sub(r'[\r\n]+', ' ', str(message or '')).strip()[:200]
    if not subject:
        raise SourceControlRefused('Give the change a message.')
    name = re.sub(r'[<>\r\n]', '', str(author or ''))[:80] or 'ScratchBird Studio'
    git(repo, 'commit', '--no-verify', '-m', subject, '--', folder, config={'user.name': name, 'user.email': 'scratchrobin@localhost'})
    return {'state': 'committed', 'commit': git(repo, 'rev-parse', 'HEAD').stdout.strip()}


def branches(repo: Path) -> dict:
    names = [l.strip().lstrip('* ').strip() for l in git(repo, 'branch', '--list', '--format=%(refname:short)', check=False).stdout.splitlines() if l.strip()]
    return {'current': current_branch(repo), 'branches': sorted(set(names))}


def create_branch(repo: Path, name: str) -> dict:
    name = ref(name, 'branch name')
    if git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).returncode != 0:
        raise SourceControlRefused('Commit something first; there is nothing to branch from.')
    if name in branches(repo)['branches']:
        raise SourceControlRefused('There is already a branch with that name.')
    git(repo, 'branch', name)
    return branches(repo)


def switch_branch(repo: Path, name: str) -> dict:
    name = ref(name, 'branch name')
    if name not in branches(repo)['branches']:
        raise SourceControlRefused('There is no such branch.')
    if any(c['state'] != 'new' or c['path'].startswith(FOLDER + '/') for c in status(repo)['changes']):
        raise SourceControlRefused('There are changes that are not committed. Commit them first; switching would carry them to the other branch.')
    git(repo, 'switch', name)
    return branches(repo)


def tag(repo: Path, name: str, message: str = '') -> list:
    name = ref(name, 'tag name')
    if git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).returncode != 0:
        raise SourceControlRefused('Commit something first; there is nothing to tag.')
    if name in tags(repo):
        raise SourceControlRefused('There is already a tag with that name.')
    git(repo, 'tag', name)
    return tags(repo)


def tags(repo: Path) -> list:
    return [l.strip() for l in git(repo, 'tag', '--list', '--sort=-creatordate', check=False).stdout.splitlines() if l.strip()][:200]


def history(repo: Path, path: str | None = None, limit: int = 50) -> list:
    args = ['log', '--max-count=%d' % max(1, min(int(limit), 200)), '--format=%H%x1f%aI%x1f%an%x1f%s%x1f%D%x1e']
    if path:
        args += ['--', _inside(path)]
    done = git(repo, *args, check=False)
    out = []
    for record in done.stdout.split('\x1e') if done.returncode == 0 else []:
        fields = record.strip('\n').split('\x1f')
        if len(fields) >= 4 and fields[0].strip():
            out.append({'commit': fields[0].strip(), 'at': fields[1], 'author': fields[2], 'subject': fields[3], 'refs': fields[4] if len(fields) > 4 else ''})
    return out


def _inside(path: str) -> str:
    text = str(path or '').replace('\\', '/')
    if not text.startswith(FOLDER + '/') or '..' in text.split('/') or text.startswith('-') or '\x00' in text:
        raise SourceControlRefused('That path is not in the structure folder.')
    return text


def _commit(value) -> str:
    text = str(value or '').strip().lower()
    if not _COMMIT.match(text):
        raise SourceControlRefused('That commit is not valid.')
    return text


def diff(repo: Path, base: str | None = None, target: str | None = None) -> dict:
    """What changed in the structure: the working copy against HEAD, or one commit against another. The text is capped; ``files`` lists every path."""
    args = ['diff', '--no-color', '--no-ext-diff', '--unified=3']
    if base and target:
        args += [_commit(base), _commit(target)]
    elif base:
        args += [_commit(base)]
    elif git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).returncode == 0:
        args += ['HEAD']
    names = git(repo, *args, '--name-status', '--', FOLDER, check=False).stdout.splitlines()
    text = git(repo, *args, '--', FOLDER, check=False).stdout
    return {'files': [{'state': {'A': 'added', 'M': 'changed', 'D': 'removed', 'R': 'renamed'}.get(l[:1], 'changed'), 'path': l.split('\t')[-1]} for l in names if l.strip()][:2000],
            'text': text[:200000], 'truncated': len(text) > 200000}


def file_at(repo: Path, path: str, commit_id: str) -> str:
    done = git(repo, 'cat-file', 'blob', '%s:%s' % (_commit(commit_id), _inside(path)), check=False)
    if done.returncode != 0:
        raise SourceControlRefused('That file is not in that commit.')
    return done.stdout


# ---- files against a database (DD-CMP-01 live to files, DD-GIT-05 drift from the files) -------------------------------------------

def _squash(text: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'--[^\n]*', '', str(text))).strip().rstrip(';').strip().lower()


def read_files(repo: Path, commit_id: str | None = None) -> dict:
    """The structure files of the repository: ``{path: text}`` as they are on disk, or as they were at ``commit_id``."""
    found = {}
    if commit_id:
        listing = git(repo, 'ls-tree', '-r', '-z', '--name-only', _commit(commit_id), '--', FOLDER, check=False).stdout           # the commit's own tree, not the index
        for name in [n for n in listing.split('\x00') if n.endswith('.sql') or n == MANIFEST][:20000]:
            found[name] = file_at(repo, name, commit_id)
        return found
    root = (Path(repo).resolve() / FOLDER)
    for path in sorted(root.rglob('*.sql')) if root.is_dir() else []:
        found[path.relative_to(Path(repo).resolve()).as_posix()] = path.read_text(encoding='utf-8', errors='replace')
    if (Path(repo) / MANIFEST).is_file():
        found[MANIFEST] = (Path(repo) / MANIFEST).read_text(encoding='utf-8', errors='replace')
    return found


def compare(files: dict, built: dict, limit: int = 500) -> dict:
    """The structure files against the objects a database has now (the output of ``layout``).

    ``changed`` objects have a file and a live definition that differ; ``formatting_only`` is the subset that differs only in white space, comments or the closing
    semicolon. ``only_in_files`` are files the database no longer has (dropped or renamed there); ``only_in_database`` are objects with no file. An object the capture
    could not write (``not_written``) is not a difference: it is listed, because Studio cannot say.
    """
    files = {p: t for p, t in files.items() if p.endswith('.sql')}
    live = {f['path']: f for f in built['files']}
    only_files = sorted(p for p in files if p not in live)
    only_db = sorted(p for p in live if p not in files)
    changed, same = [], 0
    for path in sorted(p for p in live if p in files):
        if files[path].strip() == live[path]['content'].strip():
            same += 1
            continue
        changed.append({'path': path, 'kind': live[path]['kind'], 'name': live[path]['name'], 'formatting_only': _squash(files[path]) == _squash(live[path]['content'])})
    drifted = bool(only_files or only_db or any(not c['formatting_only'] for c in changed))
    return {'drifted': drifted, 'same': same, 'changed': changed[:limit], 'changed_total': len(changed),
            'only_in_files': [{'path': p} for p in only_files[:limit]], 'only_in_files_total': len(only_files),
            'only_in_database': [{'path': p, 'kind': live[p]['kind'], 'name': live[p]['name']} for p in only_db[:limit]], 'only_in_database_total': len(only_db),
            'not_written': built['skipped'][:limit], 'not_written_total': len(built['skipped'])}


def object_diff(file_text: str, live_text: str, path: str) -> str:
    """A unified difference between a file and the live definition, for one object."""
    import difflib
    return ''.join(difflib.unified_diff(file_text.splitlines(True), live_text.splitlines(True), 'file: ' + path, 'database: ' + path, n=3))[:100000]


# ---- files against files (DD-CMP-01 files to files, DD-CMP-04, 05) --------------------------------------------------------------------------------------
# Two states of the repository's structure are compared: the working copy (the files as they are on disk, committed or not), or a branch, a tag or a commit. The first is
# the "left" (what exists), the second the "right" (what is wanted); the plan says how to get from left to right with the same rules as a plan against a database.

WORKING = 'working'


def resolve_state(repo: Path, name) -> str | None:
    """The commit a branch, tag or commit names, or None for the working copy. A name that is not a commit of this repository is refused."""
    text = str(name or '').strip()
    if not text or text == WORKING:
        return None
    done = git(repo, 'rev-parse', '--verify', '-q', ref(text, 'branch, tag or commit') + '^{commit}', check=False)
    found = done.stdout.strip().lower()
    if done.returncode != 0 or not _COMMIT.match(found):
        raise SourceControlRefused('"%s" is not a branch, tag or commit of this repository.' % text[:80])
    return found


def as_built(files: dict) -> dict:
    """The structure files in the shape ``layout`` gives a database, so one file set can stand in for the other side of a comparison."""
    known = _kinds(files)
    out = []
    for path in sorted(p for p in files if p.endswith('.sql')):
        parts_ = path.split('/')
        kind, name = known.get(path) or (parts_[2] if len(parts_) > 3 else '', parts_[-1][:-4])
        out.append({'path': path, 'content': files[path], 'kind': kind, 'name': name, 'parts': [p for p in name.split('.') if p], 'sha256': hashlib.sha256(files[path].encode('utf-8')).hexdigest()})
    return {'files': out, 'skipped': []}


def _state_engine(files: dict) -> str:
    try:
        return str(json.loads(files.get(MANIFEST) or '{}').get('engine') or '')
    except (ValueError, TypeError):
        return ''


def states(repo: Path, left, right) -> tuple:
    """``(left files, right files, engine, left commit, right commit)``; refuses an empty side and two engines."""
    a, b = resolve_state(repo, left), resolve_state(repo, right)
    fa, fb = read_files(repo, a), read_files(repo, b)
    for files, label in ((fa, left), (fb, right)):
        if not any(p.endswith('.sql') and p != MANIFEST for p in files):
            raise SourceControlRefused('"%s" has no structure files.' % (str(label or WORKING)[:80]))
    ea, eb = _state_engine(fa), _state_engine(fb)
    if ea and eb and ea != eb:
        raise SourceControlRefused('The two states are for different engines (%s and %s). Compare states of one engine.' % (ea, eb))
    return fa, fb, ea or eb, a, b


def compare_states(repo: Path, left, right, limit: int = 500) -> dict:
    """The object-level difference from ``left`` to ``right``: what is added, removed and changed, with rename proposals for the removed and the added."""
    fa, fb, engine, a, b = states(repo, left, right)
    result = compare(fb, as_built(fa), limit)                       # "files" = the wanted state (right); "database" = the existing state (left)
    known = _kinds(fb)
    proposals = rename_proposals(engine, fb, {f['path']: f for f in as_built(fa)['files']}, known) if engine else []
    return {'engine': engine, 'left': a, 'right': b, 'same': result['same'], 'changed': result['changed'], 'changed_total': result['changed_total'],
            'added': [{'path': x['path']} for x in result['only_in_files']], 'added_total': result['only_in_files_total'],
            'removed': result['only_in_database'], 'removed_total': result['only_in_database_total'], 'different': result['drifted'], 'proposals': proposals}


def plan_states(repo: Path, left, right, renames=None) -> dict:
    """The steps that would bring a database that has the ``left`` structure to the ``right`` structure (the plan of a database against files, with the left standing in for the database)."""
    fa, fb, engine, a, b = states(repo, left, right)
    if not engine:
        raise SourceControlRefused('The engine of these structure files is not recorded. Write them again from a database.')
    made = plan(engine, fb, as_built(fa), renames)
    made['not_written'] = 0
    return {**made, 'engine': engine, 'left': a, 'right': b}


def script_commit(repo: Path, file: str) -> str | None:
    """The commit that added the migration script ``file`` (the first one), or None while the script is not committed."""
    done = git(repo, 'log', '--diff-filter=A', '--format=%H', '--', 'migrations/' + str(file).replace('\\', '/').split('/')[-1], check=False)
    found = [l.strip().lower() for l in done.stdout.splitlines() if _COMMIT.match(l.strip().lower())]
    return found[-1] if done.returncode == 0 and found else None


def expected_structure(repo: Path, applied: list) -> dict:
    """What the recorded migrations should have left behind: the structure files as they were when the **latest applied script** was committed, because a script is generated
    to bring a database to the files it was committed beside. ``applied`` is ``[{number, file}]`` of the scripts that are recorded as applied and unchanged.

    Returns ``{'basis': {number, file, commit}, 'files': {...}}``, or refuses with the reason there is nothing to compare against."""
    if not applied:
        raise SourceControlRefused('No migration is recorded as applied to this database, so there is no structure it should have.')
    for item in sorted(applied, key=lambda i: -int(i['number'])):
        commit = script_commit(repo, item['file'])
        if commit is None:
            continue
        files = read_files(repo, commit)
        if not any(p.endswith('.sql') and p != MANIFEST for p in files):
            raise SourceControlRefused('The structure files at the commit of script %s are empty, so it left no structure to compare.' % item['file'])
        return {'basis': {'number': int(item['number']), 'file': item['file'], 'commit': commit}, 'files': files}
    raise SourceControlRefused('The scripts recorded as applied are not committed. Commit them, so Studio knows which structure each one was written for.')


def state_object_diff(repo: Path, left, right, path: str) -> str:
    fa, fb, _engine, _a, _b = states(repo, left, right)
    path = _inside(path)
    return object_diff(fa.get(path, ''), fb.get(path, ''), path).replace('file: ', 'left: ').replace('database: ', 'right: ')


# ---- remote: push, pull and conflicts (DD-GIT-07, DD-D27) ----------------------------------------------------------------------
#
# The network commands are those of ``bi_jobs/git_store`` (https or a repository folder only, no credential in an address, hooks off, a saved credential offered
# only to its own host, push never forced). A pull first tries to fast-forward; a remote that has moved on is merged *without committing*, so that any conflict
# stops with both versions in hand. Nothing is committed until every conflict has been resolved by a person.

def _net_error(error):
    return SourceControlRefused(str(error))


def _remote_file(repo: Path) -> Path:
    return Path(repo) / '.git' / 'robin-remote.json'


def get_remote(repo: Path) -> dict | None:
    try:
        return json.loads(_remote_file(repo).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def set_remote(repo: Path, url: str) -> dict:
    """Remember the remote of this repository (kept inside ``.git``, never committed). An address with a user or password in it is refused."""
    from pgadmin.cdeadmin.bi_jobs import git_store
    from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
    try:
        remote = git_store.validate_remote(url)
    except BIJobError as error:
        raise _net_error(error) from None
    _remote_file(repo).write_text(json.dumps({'url': remote['url']}), encoding='utf-8')
    return {'url': remote['url'], 'kind': remote['kind']}


def _remote_of(repo: Path) -> dict:
    from pgadmin.cdeadmin.bi_jobs import git_store
    from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
    saved = get_remote(repo)
    if not saved:
        raise SourceControlRefused('This repository has no remote yet. Give its address first.')
    try:
        return git_store.validate_remote(saved['url'])
    except BIJobError as error:
        raise _net_error(error) from None


def merge_in_progress(repo: Path) -> bool:
    return git(repo, 'rev-parse', '--verify', '-q', 'MERGE_HEAD', check=False).returncode == 0


def conflicts(repo: Path) -> list:
    """The files left unresolved by a merge: ``[{path, in_structure, mine, theirs}]``, each side's text (``None`` where that side removed the file)."""
    listing = git(repo, 'ls-files', '-u', '-z', check=False).stdout
    paths = sorted({entry.split('\t', 1)[1] for entry in listing.split('\x00') if '\t' in entry})
    out = []
    for path in paths[:200]:
        inside = path.startswith(FOLDER + '/') and '..' not in path.split('/')
        side = {}
        for stage, name in ((2, 'mine'), (3, 'theirs')):
            done = git(repo, 'show', ':%d:%s' % (stage, path), check=False) if inside else None
            side[name] = done.stdout[:200000] if done is not None and done.returncode == 0 else None
        out.append({'path': path, 'in_structure': inside, **side})
    return out


def _settle_manifest(repo: Path) -> None:
    """The manifest is derived from the files, so a conflict in it is not a person's to settle: take this side's for now; it is rebuilt before the merge is committed."""
    unmerged = {e.split('\t', 1)[1] for e in git(repo, 'ls-files', '-u', '-z', check=False).stdout.split('\x00') if '\t' in e}
    if MANIFEST in unmerged:
        mine = git(repo, 'show', ':2:' + MANIFEST, check=False)
        theirs = git(repo, 'show', ':3:' + MANIFEST, check=False)
        (Path(repo) / MANIFEST).write_text(mine.stdout if mine.returncode == 0 else theirs.stdout, encoding='utf-8', newline='\n')
        git(repo, 'add', '--', MANIFEST)


def _rebuild_manifest(repo: Path) -> None:
    """After a merge: list the files that are there, with their hashes, keeping the kind and name each manifest recorded for them."""
    root = Path(repo).resolve()
    known = {}
    for text in (git(repo, 'show', 'MERGE_HEAD:' + MANIFEST, check=False).stdout, (root / MANIFEST).read_text(encoding='utf-8') if (root / MANIFEST).exists() else ''):
        try:
            data = json.loads(text)
        except ValueError:
            continue
        for item in data.get('files') or []:
            known[item.get('path')] = item
    try:
        base = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        base = {'format': 'cdeadmin.structure-files.v1', 'engine': '', 'revision': '', 'not_written': []}
    files = []
    for path, content in sorted(read_files(repo).items()):
        was = known.get(path) or {}
        parts = path.split('/')
        files.append({'path': path, 'kind': was.get('kind') or (parts[2] if len(parts) > 3 else ''), 'name': was.get('name') or parts[-1][:-4],
                      'sha256': hashlib.sha256(content.encode('utf-8')).hexdigest()})
    base.update(files=files, revision='')
    (root / MANIFEST).write_text(json.dumps(base, indent=2, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    git(repo, 'add', '--', MANIFEST)


def _finish(repo: Path, message: str, author: str) -> dict:
    if merge_in_progress(repo):
        _rebuild_manifest(repo)
    name = re.sub(r'[<>\r\n]', '', str(author or ''))[:80] or 'ScratchBird Studio'
    git(repo, 'commit', '--no-verify', '-m', re.sub(r'[\r\n]+', ' ', message)[:200], config={'user.name': name, 'user.email': 'scratchrobin@localhost'})
    return {'commit': git(repo, 'rev-parse', 'HEAD').stdout.strip()}


def pull(repo: Path, credential, author: str) -> dict:
    """Bring in the remote's changes to the current branch. ``state``: ``current``, ``updated`` (fast-forward), ``merged`` (merged, no conflict) or ``conflict``."""
    from pgadmin.cdeadmin.bi_jobs import git_store
    from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
    remote, branch = _remote_of(repo), current_branch(repo)
    if not branch:
        raise SourceControlRefused('The repository is not on a branch.')
    if merge_in_progress(repo):
        raise SourceControlRefused('A merge is waiting for you: resolve the conflicts, or cancel the merge.')
    if any(c['state'] != 'new' or c['path'].startswith(FOLDER + '/') for c in status(repo)['changes']):
        raise SourceControlRefused('There are changes that are not committed. Commit them first; a pull would mix them with the remote\'s.')
    before = git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).stdout.strip() or None
    try:
        git_store._net(repo, remote, 'pull', '--ff-only', '--no-rebase', '--no-edit', '--no-recurse-submodules', '--', remote['url'], branch, credential=credential, identity=author)
    except BIJobError as error:
        if not re.search(r'fast-forward|diverging|not possible', getattr(error, 'raw', str(error)), re.I):
            raise _net_error(error) from None
        try:
            git_store._net(repo, remote, 'pull', '--no-ff', '--no-commit', '--no-rebase', '--no-edit', '--no-recurse-submodules', '--', remote['url'], branch, credential=credential, identity=author)
        except BIJobError as inner:
            if not merge_in_progress(repo):
                raise _net_error(inner) from None
    after = git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).stdout.strip() or None
    if merge_in_progress(repo):
        _settle_manifest(repo)
        left = conflicts(repo)
        if left:
            return {'state': 'conflict', 'conflicts': left}
        return {'state': 'merged', **_finish(repo, 'Merge of %s' % branch, author)}
    return {'state': 'current' if before == after else 'updated', 'before': before, 'after': after}


def resolve(repo: Path, path: str, choice: str, text: str | None = None) -> dict:
    """Settle one conflicted file: ``mine``, ``theirs`` or ``edit`` (with ``text``). Only files in the structure folder can be settled here."""
    if not merge_in_progress(repo):
        raise SourceControlRefused('There is no merge waiting.')
    rel = _inside(path)
    found = next((c for c in conflicts(repo) if c['path'] == rel), None)
    if found is None:
        raise SourceControlRefused('That file is not in conflict.')
    if choice not in ('mine', 'theirs', 'edit'):
        raise SourceControlRefused('Choose to keep mine, take theirs or edit.')
    if choice == 'edit':
        if not isinstance(text, str) or re.search(r'^(<<<<<<<|=======|>>>>>>>)', text, re.M):
            raise SourceControlRefused('The text still has conflict markers (<<<<<<<, =======, >>>>>>>). Remove them.')
        content = text
    else:
        content = found[choice]
    target = (Path(repo).resolve() / rel).resolve()
    if (Path(repo).resolve() / FOLDER).resolve() not in target.parents:
        raise SourceControlRefused('That path is outside the structure folder.')
    if content is None:                                    # that side removed the file
        target.unlink(missing_ok=True)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8', newline='\n')
    git(repo, 'add', '-A', '--', rel)
    return {'remaining': len(conflicts(repo))}


def finish_merge(repo: Path, author: str) -> dict:
    if not merge_in_progress(repo):
        raise SourceControlRefused('There is no merge waiting.')
    if conflicts(repo):
        raise SourceControlRefused('Some files are still in conflict. Settle every one first; nothing is committed until then.')
    return _finish(repo, 'Merge of %s' % (current_branch(repo) or 'the remote'), author)


def abort_merge(repo: Path) -> dict:
    if not merge_in_progress(repo):
        raise SourceControlRefused('There is no merge waiting.')
    git(repo, 'merge', '--abort')
    return {'aborted': True}


def push(repo: Path, credential) -> dict:
    from pgadmin.cdeadmin.bi_jobs import git_store
    from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
    remote, branch = _remote_of(repo), current_branch(repo)
    if not branch:
        raise SourceControlRefused('The repository is not on a branch.')
    if merge_in_progress(repo):
        raise SourceControlRefused('A merge is waiting for you: resolve the conflicts first.')
    try:
        return git_store.push(repo, remote, branch, credential=credential)
    except BIJobError as error:
        raise _net_error(error) from None


# ---- migrations from the files (DD-GIT-03) ---------------------------------------------------------------------------------------
#
# A migration is a numbered SQL script, ``migrations/NNNN_<name>.sql``, made from the difference between the structure files and a database. It is a script to *read and
# run by a person*: nothing here runs it. Creates come first in dependency order, then what needs a person's judgement, then drops last, flagged destructive.

RANK = ['schema', 'extension', 'sequence', 'type', 'domain', 'table', 'function', 'procedure', 'view', 'materialized-view', 'index', 'trigger', 'constraint']
_NAME = re.compile(r'[^a-z0-9]+')


def _rank(kind: str) -> int:
    return RANK.index(kind) if kind in RANK else len(RANK)


def _kinds(files: dict) -> dict:
    """``{path: (kind, name)}`` from the files' manifest, falling back to the folder a file is in."""
    out = {}
    try:
        for item in json.loads(files.get(MANIFEST) or '{}').get('files') or []:
            out[item['path']] = (item.get('kind') or '', item.get('name') or '')
    except (ValueError, KeyError, TypeError):
        pass
    return out


# -- renames and moves (DD-CMP-03) -----------------------------------------------------------------------------------------------------------------------
# A rename is never guessed: a drop and a create of the same kind whose definitions match once the object's own name is set aside are PROPOSED, and the person confirms
# each pair (or pairs two objects of their own choosing). A confirmed pair becomes one rename step instead of a drop and a create. Only the statements below are written;
# an engine or kind not listed here keeps the drop and the create, and says why.

_Q = {'mysql': '`', 'mariadb': '`'}
_RENAMES = {                                   # (engine, kind): (rename template, move template or None); {obj} is the qualified old name, {new} the bare new name
    ('postgresql', 'table'): ('ALTER TABLE {obj} RENAME TO {new}', 'ALTER TABLE {obj} SET SCHEMA {schema}'),
    ('postgresql', 'view'): ('ALTER VIEW {obj} RENAME TO {new}', 'ALTER VIEW {obj} SET SCHEMA {schema}'),
    ('postgresql', 'sequence'): ('ALTER SEQUENCE {obj} RENAME TO {new}', 'ALTER SEQUENCE {obj} SET SCHEMA {schema}'),
    ('postgresql', 'index'): ('ALTER INDEX {obj} RENAME TO {new}', 'ALTER INDEX {obj} SET SCHEMA {schema}'),
    ('sqlite', 'table'): ('ALTER TABLE {obj} RENAME TO {new}', None), ('duckdb', 'table'): ('ALTER TABLE {obj} RENAME TO {new}', None),
    ('duckdb', 'view'): ('ALTER VIEW {obj} RENAME TO {new}', None), ('mysql', 'table'): ('RENAME TABLE {obj} TO {target}', None),
    ('mariadb', 'table'): ('RENAME TABLE {obj} TO {target}', None), ('mysql', 'view'): ('RENAME TABLE {obj} TO {target}', None), ('mariadb', 'view'): ('RENAME TABLE {obj} TO {target}', None),
}
_PROPOSE_AT = 0.8


def _ident(engine: str, text: str) -> str:
    q = _Q.get(engine, '"')
    return q + str(text).replace(q, q * 2) + q


def _qualified(engine: str, parts: list) -> str:
    return '.'.join(_ident(engine, p) for p in parts)


def _blank_name(text: str, parts: list) -> str:
    """The definition with the object's own name (qualified or bare, quoted or not) replaced by a placeholder, so two objects that differ only by name match."""
    out = str(text)
    for token in sorted({'.'.join(parts), parts[-1]} if parts else set(), key=len, reverse=True):
        out = re.sub(r'[\"`]?%s[\"`]?' % re.escape(token), '@name', out, flags=re.I) if token else out
    return _squash(out)


def _similar(a: str, b: str) -> float:
    import difflib
    return 1.0 if a == b else round(difflib.SequenceMatcher(None, a, b, autojunk=False).ratio(), 3)


def _parts_of(item: dict, fallback: str) -> list:
    return [str(p) for p in (item.get('parts') or fallback.split('.')) if str(p) != '']


def rename_statements(engine: str, kind: str, old: list, new: list) -> list:
    """The statements that turn the object at ``old`` into the one at ``new``, or ``[]`` if Studio does not write this rename for this engine and kind."""
    found = _RENAMES.get((engine, kind))
    if not found or not old or not new:
        return []
    rename, move = found
    if kind == 'index' and len(new) != len(old):
        return []
    schema_old, schema_new = (old[0] if len(old) > 1 else None), (new[0] if len(new) > 1 else None)
    base_old, base_new = old[-1], new[-1]
    if (schema_old is None) != (schema_new is None):
        return []
    out = []
    current = list(old)
    if base_old != base_new:
        if engine in ('mysql', 'mariadb'):
            return [rename.format(obj=_qualified(engine, old), target=_qualified(engine, new))]
        out.append(rename.format(obj=_qualified(engine, current), new=_ident(engine, base_new)))
        current = current[:-1] + [base_new]
    if schema_old != schema_new:
        if move is None:
            return [rename.format(obj=_qualified(engine, old), target=_qualified(engine, new))] if engine in ('mysql', 'mariadb') and not out else []
        out.append(move.format(obj=_qualified(engine, current), schema=_ident(engine, schema_new)))
    return out


# -- column renames (DD-CMP-03, second half) -------------------------------------------------------------------------------------------------------------
# Inside a table that exists in both places, a column the database has and the files lack, beside a column the files have and the database lacks, may be one column under two names. It is
# PROPOSED, never assumed, and a confirmed pair becomes one RENAME COLUMN step. A proposal is an entry of the same list as an object rename, with ``kind`` ``column`` and ``from`` and
# ``to`` of the form ``<table file path>#<column>``.

_COLUMN_RENAME = {'postgresql': 'ALTER TABLE {table} RENAME COLUMN {old} TO {new}', 'sqlite': 'ALTER TABLE {table} RENAME COLUMN {old} TO {new}',
                  'duckdb': 'ALTER TABLE {table} RENAME COLUMN {old} TO {new}', 'mysql': 'ALTER TABLE {table} RENAME COLUMN {old} TO {new}',
                  'mariadb': 'ALTER TABLE {table} RENAME COLUMN {old} TO {new}', 'firebird': 'ALTER TABLE {table} ALTER COLUMN {old} TO {new}'}
_COLUMN_NOTE = {'mysql': 'Needs MySQL 8.0 or later.', 'mariadb': 'Needs MariaDB 10.5.2 or later.', 'sqlite': 'Needs SQLite 3.25 or later (Studio supports 3.35 and later).'}
_NOT_COLUMN = {'constraint', 'primary', 'unique', 'foreign', 'check', 'key', 'index', 'exclude', 'like', 'fulltext', 'spatial', 'period'}
_TYPE_END = re.compile(r'\b(not|null|default|primary|references|check|collate|unique|generated|auto_increment|autoincrement|comment|constraint|identity|as|on)\b', re.I)


def _body(text: str) -> str:
    start = str(text).find('(')
    if start < 0:
        return ''
    depth, quote = 0, None
    for i in range(start, len(text)):
        c = text[i]
        if quote:
            if c == quote:
                quote = None
        elif c in '\'"`':
            quote = c
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return ''


def _split(body: str) -> list:
    out, depth, quote, cur = [], 0, None, []
    for c in body:
        if quote:
            cur.append(c)
            if c == quote:
                quote = None
        elif c in '\'"`':
            quote = c
            cur.append(c)
        elif c == '(':
            depth += 1
            cur.append(c)
        elif c == ')':
            depth -= 1
            cur.append(c)
        elif c == ',' and depth == 0:
            out.append(''.join(cur))
            cur = []
        else:
            cur.append(c)
    out.append(''.join(cur))
    return [x.strip() for x in out if x.strip()]


def table_columns(text: str) -> list:
    """The columns a CREATE TABLE defines: ``[{'name', 'type', 'rest'}]`` (``rest`` is the definition after the name, loosely normalised), or ``[]`` where the text is not one."""
    body = _body(re.sub(r'--[^\n]*', '', str(text)))
    cols = []
    for item in _split(body):
        m = re.match(r'^(?:"((?:[^"]|"")+)"|`((?:[^`]|``)+)`|(\w+))\s*(.*)$', item, re.S)
        if not m:
            continue
        name = (m.group(1) or m.group(2) or m.group(3))
        if m.group(3) and name.lower() in _NOT_COLUMN:
            continue
        rest = m.group(4)
        end = _TYPE_END.search(rest)
        kind = _loose(rest[:end.start()] if end else rest)
        cols.append({'name': name.replace('""', '"').replace('``', '`'), 'type': kind, 'rest': _loose(rest)})
    return cols


def _loose(text: str) -> str:
    return _squash(str(text).replace('"', '').replace('`', ''))


def column_proposals(engine: str, files: dict, live: dict, known: dict) -> list:
    """Columns that look renamed inside tables both the files and the database have."""
    sql = {p: t for p, t in files.items() if p.endswith('.sql')}
    out = []
    for path in sorted(p for p in sql if p in live):
        kind = (known.get(path) or ('', ''))[0] or live[path].get('kind') or (path.split('/')[2] if len(path.split('/')) > 3 else '')
        if kind != 'table' or _squash(sql[path]) == _squash(live[path]['content']):
            continue
        have, want = table_columns(live[path]['content']), table_columns(sql[path])
        if not have or not want:
            continue
        gone = [(i, c) for i, c in enumerate(have) if c['name'] not in {w['name'] for w in want}]
        new = [(i, c) for i, c in enumerate(want) if c['name'] not in {h['name'] for h in have}]
        scored = []
        for i, a in gone:
            for j, b in new:
                if a['type'] != b['type'] or not a['type']:
                    continue
                scored.append((1.0 if a['rest'] == b['rest'] else 0.85, -abs(i - j), a, b))
        scored.sort(key=lambda x: (-x[0], -x[1], x[2]['name'], x[3]['name']))
        used_a, used_b, picked = set(), set(), []
        for score, _near, a, b in scored:
            if a['name'] in used_a or b['name'] in used_b:
                continue
            used_a.add(a['name'])
            used_b.add(b['name'])
            picked.append((score, a, b))
        for score, a, b in picked:
            statement = _COLUMN_RENAME.get(engine)
            ties = sum(1 for s, _n, x, y in scored if (x['name'] == a['name'] or y['name'] == b['name']) and s == score) > 1
            out.append({'from': '%s#%s' % (path, a['name']), 'to': '%s#%s' % (path, b['name']), 'kind': 'column', 'from_name': '%s.%s' % (path.split('/')[-1][:-4], a['name']),
                        'to_name': b['name'], 'similarity': score, 'identical': score == 1.0 and not ties,
                        'basis': ('The column is defined the same apart from its name.' if score == 1.0 else 'The column has the same type; its other settings differ.') + (' Several columns fit; check each pair.' if ties else ''),
                        'can_rename': bool(statement), 'statements': [column_statement(engine, live[path], a['name'], b['name'])] if statement else [],
                        'note': (_COLUMN_NOTE.get(engine, '') if statement else 'Studio does not write a column rename for %s.' % engine)})
    return out


def column_statement(engine: str, item: dict, old: str, new: str) -> str:
    return _COLUMN_RENAME[engine].format(table=_qualified(engine, _parts_of(item, item['name'])), old=_ident(engine, old), new=_ident(engine, new))


def substitute_columns(text: str, pairs: list) -> str:
    """The definition with each renamed column's name replaced, so it can be compared with the file once the renames are accounted for."""
    out = str(text)
    for old, new in pairs:
        out = re.sub(r'(?P<q>["`]?)\b%s\b(?P=q)' % re.escape(old), lambda m, n=new: '%s%s%s' % (m.group('q'), n, m.group('q')), out, flags=re.I)
    return out


def rename_proposals(engine: str, files: dict, live: dict, known: dict) -> list:
    """Pairs of (an object the database has and the files do not) and (a file the database lacks) of one kind that look like one object under two names."""
    sql = {p: t for p, t in files.items() if p.endswith('.sql')}
    drops = [live[p] for p in sorted(live) if p not in sql]
    creates = [p for p in sorted(sql) if p not in live]
    scored = []
    for d in drops:
        for path in creates:
            kind, name = known.get(path) or (path.split('/')[2] if len(path.split('/')) > 3 else '', path.split('/')[-1][:-4])
            if kind != d['kind']:
                continue
            new = _parts_of({}, name)
            score = _similar(_blank_name(d['content'], _parts_of(d, d['name'])), _blank_name(sql[path], new))
            if score >= _PROPOSE_AT:
                scored.append((score, d['path'], path, d, kind, name, new))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    used_a, used_b, out = set(), set(), []
    for score, dpath, cpath, d, kind, name, new in scored:
        if dpath in used_a or cpath in used_b:
            continue
        used_a.add(dpath)
        used_b.add(cpath)
        old = _parts_of(d, d['name'])
        statements = rename_statements(engine, kind, old, new)
        out.append({'from': dpath, 'to': cpath, 'kind': kind, 'from_name': d['name'], 'to_name': name, 'similarity': score, 'identical': score == 1.0,
                    'basis': 'The definitions are the same apart from the name.' if score == 1.0 else 'The definitions are %d%% alike once the name is set aside.' % int(score * 100),
                    'can_rename': bool(statements), 'statements': statements,
                    'note': '' if statements else 'Studio does not write a rename of a %s for %s, so this stays a drop and a create.' % (kind, engine)})
    return out + column_proposals(engine, files, live, known)


def plan(engine: str, files: dict, built: dict, renames=None) -> dict:
    """Statements that would bring the database to the files: ``{'steps': [...], 'destructive': n, 'review': n, 'creates': n, 'drops': n}``.

    A step is ``{action, kind, name, statement, destructive, note}``. ``create``: an object in the files the database lacks (the file is its statement). ``drop``: an
    object the database has that the files do not (written by Schema Comparison's own renderer). ``review``: a definition that differs; Studio does not write ALTER statements
    for a changed definition, so the step is a comment with the two definitions' difference, never a guess.
    """
    from .schema_compare import SchemaCompareRefused, render
    live = {f['path']: f for f in built['files']}
    known = _kinds(files)
    sql = {p: t for p, t in files.items() if p.endswith('.sql')}
    steps = []
    proposals = rename_proposals(engine, files, live, known)
    confirmed, columns = {}, {}
    for pair in renames or []:
        if isinstance(pair, dict) and '#' in str(pair.get('from')):
            a, b = str(pair.get('from')).rsplit('#', 1), str(pair.get('to')).rsplit('#', 1)
            ok = next((p for p in proposals if p['from'] == pair['from'] and p['to'] == pair['to'] and p['kind'] == 'column'), None)
            if len(a) != 2 or len(b) != 2 or a[0] != b[0] or ok is None or not ok['can_rename']:
                raise SourceControlRefused('A confirmed column rename is not one Studio proposes for this plan. Preview the plan again.')
            columns.setdefault(a[0], []).append((a[1], b[1], ok))
            continue
        if not isinstance(pair, dict) or pair.get('from') not in live or pair.get('from') in sql or pair.get('to') not in sql or pair.get('to') in live:
            raise SourceControlRefused('A confirmed rename names an object that is not a drop and a create in this plan. Preview the plan again.')
        confirmed[pair['from']] = pair['to']
    if len(set(confirmed.values())) != len(confirmed):
        raise SourceControlRefused('Two objects cannot be renamed to the same name.')
    done_from, done_to = set(), set()
    for dpath, cpath in sorted(confirmed.items()):
        d = live[dpath]
        kind, name = known.get(cpath) or (cpath.split('/')[2] if len(cpath.split('/')) > 3 else '', cpath.split('/')[-1][:-4])
        if kind != d['kind']:
            raise SourceControlRefused('%s and %s are not the same kind of object, so one cannot be a rename of the other.' % (d['name'], name))
        old, new = _parts_of(d, d['name']), _parts_of({}, name)
        statements = rename_statements(engine, kind, old, new)
        if not statements:
            raise SourceControlRefused('Studio does not write a rename of a %s for %s. Leave it as a drop and a create.' % (kind, engine))
        steps.append({'action': 'rename', 'kind': kind, 'name': '%s to %s' % (d['name'], name), 'path': cpath, 'from_path': dpath, 'statement': ';\n'.join(statements) + ';', 'destructive': False,
                      'note': 'The object keeps its data; objects that refer to it follow it where the engine does that.'})
        like = _similar(_blank_name(d['content'], old), _blank_name(sql[cpath], new))
        if like < 1.0:
            difference = object_diff(d['content'], sql[cpath], cpath)
            note = 'After the rename the definition still differs from the file. Studio does not write ALTER statements for that; the difference between the database (-) and the files (+):'
            steps.append({'action': 'review', 'kind': kind, 'name': name, 'path': cpath + '#after-rename', 'note': note, 'destructive': False,
                          'statement': '\n'.join('-- ' + line for line in [note, *difference.splitlines()[:200]])})
        done_from.add(dpath)
        done_to.add(cpath)
    for path in sorted(p for p in sql if p not in live and p not in done_to):
        parts = path.split('/')
        kind, name = known.get(path) or (parts[2] if len(parts) > 3 else '', parts[-1][:-4])
        steps.append({'action': 'create', 'kind': kind, 'name': name, 'path': path, 'statement': sql[path].strip(), 'destructive': False, 'note': ''})
    for table, pairs in sorted(columns.items()):
        item = live[table]
        for old, new, found in pairs:
            steps.append({'action': 'rename', 'kind': 'column', 'name': '%s.%s to %s' % (table.split('/')[-1][:-4], old, new), 'path': '%s#rename:%s:%s' % (table, old, new), 'from_path': table,
                          'statement': found['statements'][0] + ';', 'destructive': False, 'note': 'The column keeps its data. ' + found['note']})
    for path in sorted(p for p in sql if p in live and sql[p].strip() != live[p]['content'].strip()):
        if _squash(sql[path]) == _squash(live[path]['content']):
            continue                                               # formatting only: not a change
        item = live[path]
        if path in columns:
            moved = substitute_columns(item['content'], [(o, n) for o, n, _f in columns[path]])
            if _loose(moved) == _loose(sql[path]):
                continue                                           # the renames are the whole difference
        note = 'Studio does not write ALTER statements for a changed definition. Decide how to change %s %s; the difference between the database (-) and the files (+):' % (item['kind'], item['name'])
        difference = object_diff(live[path]['content'], sql[path], path)
        if path in columns:
            note = 'After the column renames the definition still differs from the file. Studio does not write ALTER statements for that; the difference between the database with the renames (-) and the files (+):'
            difference = object_diff(substitute_columns(item['content'], [(o, n) for o, n, _f in columns[path]]), sql[path], path)
        steps.append({'action': 'review', 'kind': item['kind'], 'name': item['name'], 'path': path, 'destructive': False, 'note': note,
                      'statement': '\n'.join('-- ' + line for line in [note, *difference.splitlines()[:200]])})
    for path in sorted(p for p in live if p not in sql and p not in done_from):
        item = live[path]
        try:
            written = render(engine, {'action': 'drop', 'kind': item['kind'], 'qualifiedName': item['name']}, {'native': {'path': item.get('parts') or item['name'].split('.')}})
            statement, executable = written['nativeStatement'], written['executable']
        except SchemaCompareRefused as error:
            statement, executable = '-- Studio cannot write a drop for %s %s: %s' % (item['kind'], item['name'], error), False
        steps.append({'action': 'drop', 'kind': item['kind'], 'name': item['name'], 'path': path, 'statement': statement, 'destructive': executable,
                      'note': 'Removes the object and the data it holds; it cannot be recreated from the schema.' if executable else ''})
    order = {'rename': 0, 'create': 1, 'review': 2, 'drop': 3}
    steps.sort(key=lambda s: (order[s['action']], _rank(s['kind']) if s['action'] != 'drop' else -_rank(s['kind']), s['name']))
    count = lambda a: sum(1 for s in steps if s['action'] == a)  # noqa: E731
    return {'steps': steps, 'creates': count('create'), 'drops': count('drop'), 'review': count('review'), 'renames': count('rename'), 'destructive': sum(1 for s in steps if s['destructive']),
            'not_written': len(built['skipped']), 'proposals': [p for p in proposals if p['from'] not in confirmed and not any(p['from'] == '%s#%s' % (t, o) for t, ps in columns.items() for o, _n, _f in ps)]}


def script(engine: str, name: str, made: dict) -> str:
    """The text of the numbered script: a header that says what it is, then the steps in order, each marked."""
    lines = ['-- Migration: %s' % re.sub(r'[\r\n]+', ' ', name)[:200], '-- Engine: %s' % engine,
             '-- Made by ScratchBird Studio from the difference between the structure files and a database. Read it before you run it: Studio does not run it.',
             '-- %d to rename, %d to create, %d to review, %d to drop (%d destructive). %d objects could not be compared and are not in this script.' % (
                 made.get('renames', 0), made['creates'], made['review'], made['drops'], made['destructive'], made['not_written']), '']
    for number, step in enumerate(made['steps'], 1):
        lines.append('-- Step %d: %s %s %s%s' % (number, step['action'].upper(), step['kind'], step['name'], '  [DESTRUCTIVE]' if step['destructive'] else ''))
        if step['note'] and step['action'] != 'review':
            lines.append('-- ' + step['note'])
        lines += [step['statement'].rstrip(), '']
    return '\n'.join(lines).rstrip() + '\n'


def next_number(repo: Path) -> int:
    folder = Path(repo) / MIGRATIONS
    taken = [int(m.group(1)) for p in folder.glob('*.sql') for m in [re.match(r'^(\d{4,})_', p.name)] if m] if folder.is_dir() else []
    return max(taken, default=0) + 1


def write_migration(repo: Path, name: str, text: str) -> str:
    """Write the next numbered script and return its path. An existing script is never overwritten or changed."""
    label = _NAME.sub('-', str(name or '').lower()).strip('-')[:60]
    if not label:
        raise SourceControlRefused('Give the migration a name.')
    folder = Path(repo).resolve() / MIGRATIONS
    folder.mkdir(exist_ok=True)
    rel = '%s/%04d_%s.sql' % (MIGRATIONS, next_number(repo), label)
    target = Path(repo).resolve() / rel
    with open(target, 'x', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    return rel


def migrations(repo: Path) -> list:
    folder = Path(repo) / MIGRATIONS
    return sorted(p.name for p in folder.glob('*.sql')) if folder.is_dir() else []
