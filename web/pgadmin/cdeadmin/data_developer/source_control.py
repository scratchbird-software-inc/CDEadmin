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
repository hooks off, no prompt, no shell and every name checked (nothing that starts with a dash, no ``..``). Push and pull are separate (DD-GIT-07) and are not here.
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
ALLOWED = frozenset({'init', 'rev-parse', 'symbolic-ref', 'add', 'status', 'commit', 'log', 'diff', 'branch', 'switch', 'tag', 'cat-file', 'show', 'ls-files'})
_REF = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$')
_COMMIT = re.compile(r'^[0-9a-f]{7,40}$')
_SAFE = re.compile(r'[A-Za-z0-9_ .-]')
_TIMEOUT = 30


class SourceControlRefused(ValueError):
    """A request Robin will not carry out; the message is written to be shown."""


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
        files.append({'path': rel, 'content': text, 'kind': kind, 'name': name, 'sha256': hashlib.sha256(text.encode('utf-8')).hexdigest()})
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


def commit(repo: Path, message: str, author: str) -> dict:
    """Commit what is in the ``structure`` folder (added, changed and removed files alike)."""
    git(repo, 'add', '-A', '--', FOLDER)
    if not git(repo, 'status', '--porcelain', '--', FOLDER).stdout.strip():
        return {'state': 'unchanged', 'commit': git(repo, 'rev-parse', '--verify', '-q', 'HEAD', check=False).stdout.strip() or None}
    subject = re.sub(r'[\r\n]+', ' ', str(message or '')).strip()[:200]
    if not subject:
        raise SourceControlRefused('Give the change a message.')
    name = re.sub(r'[<>\r\n]', '', str(author or ''))[:80] or 'ScratchRobin'
    git(repo, 'commit', '--no-verify', '-m', subject, '--', FOLDER, config={'user.name': name, 'user.email': 'scratchrobin@localhost'})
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
        listing = git(repo, 'ls-files', '-z', '--with-tree=%s' % _commit(commit_id), '--', FOLDER, check=False).stdout
        for name in [n for n in listing.split('\x00') if n.endswith('.sql')][:20000]:
            found[name] = file_at(repo, name, commit_id)
        return found
    root = (Path(repo).resolve() / FOLDER)
    for path in sorted(root.rglob('*.sql')) if root.is_dir() else []:
        found[path.relative_to(Path(repo).resolve()).as_posix()] = path.read_text(encoding='utf-8', errors='replace')
    return found


def compare(files: dict, built: dict, limit: int = 500) -> dict:
    """The structure files against the objects a database has now (the output of ``layout``).

    ``changed`` objects have a file and a live definition that differ; ``formatting_only`` is the subset that differs only in white space, comments or the closing
    semicolon. ``only_in_files`` are files the database no longer has (dropped or renamed there); ``only_in_database`` are objects with no file. An object the capture
    could not write (``not_written``) is not a difference: it is listed, because Robin cannot say.
    """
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
