##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Tracker links: a read-only reference to an issue in another system, with a cached snapshot (PM-LINK, PM-WI-02, PM-D3, PM-D30; owner direction 2026-12-28).

**Tracker provider model.** One declaration per tracker in ``PROVIDERS``: the hosts it may be read from, how an issue's web address becomes its key and its API request, and how the answer
maps to the snapshot fields. Adding a tracker adds a declaration; ``TrackerLinks`` does not change. Built in: GitHub Issues, GitLab Issues, Jira (Cloud) and Azure DevOps work items.

**What it does.** A person pastes an issue's web address; the host recognises the tracker, reads the issue once and keeps the key, title, status, assignee, priority, last-updated time, the address
and "as of". A link may name a Studio object (an incident, an asset, a work item and so on). Refresh is on demand and by a scheduled job. A tracker that is down or slow never blocks: the link keeps its
last snapshot and says why the refresh failed; a snapshot older than **twice its refresh interval** (15 minutes by default) is **stale**.
**It never creates, edits, transitions or comments** (PM-D3): only GET requests are made.

**What it will not do.** It reads only from the hosts a provider declares (plus ones the operator adds in ``CDEADMIN_TRACKER_HOSTS``), only over https, never follows a redirect, and takes at most
1 MiB of answer. **Credentials are not held** (see *Not built* in docs/PROJECT_MANAGER.md): without a token a private issue reads as *not readable*, and the link keeps its address.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreError, WorkStoreNotFound
from .support import _Scoped

LINK_KINDS = ('', 'incident', 'asset', 'work_item', 'connection', 'design', 'job', 'alert', 'release')
REFRESH_MINUTES = 15
MAX_BYTES = 1024 * 1024
TIMEOUT = 10


def _g(data, *path, default=''):
    for step in path:
        data = data.get(step) if isinstance(data, dict) else None
        if data is None:
            return default
    return data if data != '' else default


def _github(url, m):
    owner, repo, num = m.group(1), m.group(2), m.group(3)
    return {'key': '%s/%s#%s' % (owner, repo, num), 'api': 'https://api.github.com/repos/%s/%s/issues/%s' % (owner, repo, num), 'headers': {'Accept': 'application/vnd.github+json'}}


def _gitlab(url, m):
    path, num = m.group(1), m.group(2)
    host = urllib.parse.urlsplit(url).netloc
    return {'key': '%s#%s' % (path, num), 'api': 'https://%s/api/v4/projects/%s/issues/%s' % (host, urllib.parse.quote(path, safe=''), num), 'headers': {'Accept': 'application/json'}}


def _jira(url, m):
    host = urllib.parse.urlsplit(url).netloc
    return {'key': m.group(1), 'api': 'https://%s/rest/api/3/issue/%s?fields=summary,status,assignee,priority,updated' % (host, m.group(1)), 'headers': {'Accept': 'application/json'}}


def _azure(url, m):
    org, project, num = m.group(1), m.group(2), m.group(3)
    return {'key': '%s/%s#%s' % (org, urllib.parse.unquote(project), num), 'api': 'https://dev.azure.com/%s/_apis/wit/workitems/%s?api-version=7.1' % (org, num), 'headers': {'Accept': 'application/json'}}


# id -> declaration. ``hosts``: exact host names ("*.x" is any sub-domain of x). ``match``: the web address pattern. ``request``: web address -> key, API address, headers. ``snapshot``: answer -> fields.
PROVIDERS: dict[str, dict[str, Any]] = {
    'github': {'label': 'GitHub Issues', 'hosts': ('github.com',), 'match': re.compile(r'^https://github\.com/([\w.-]+)/([\w.-]+)/issues/(\d+)/?$'), 'request': _github,
               'snapshot': lambda d: {'title': _g(d, 'title'), 'status': _g(d, 'state'), 'assignee': _g(d, 'assignee', 'login'), 'priority': ','.join(l.get('name', '') for l in d.get('labels', []) if isinstance(l, dict) and l.get('name', '').lower().startswith('priority'))[:100], 'remote_updated': _g(d, 'updated_at')}},
    'gitlab': {'label': 'GitLab Issues', 'hosts': ('gitlab.com',), 'match': re.compile(r'^https://[\w.-]+/((?:[\w.-]+/)+[\w.-]+)/-/issues/(\d+)/?$'), 'request': _gitlab,
               'snapshot': lambda d: {'title': _g(d, 'title'), 'status': _g(d, 'state'), 'assignee': _g(d, 'assignee', 'username'), 'priority': '', 'remote_updated': _g(d, 'updated_at')}},
    'jira': {'label': 'Jira Cloud', 'hosts': ('*.atlassian.net',), 'match': re.compile(r'^https://[\w.-]+\.atlassian\.net/browse/([A-Z][A-Z0-9_]+-\d+)/?$'), 'request': _jira,
             'snapshot': lambda d: {'title': _g(d, 'fields', 'summary'), 'status': _g(d, 'fields', 'status', 'name'), 'assignee': _g(d, 'fields', 'assignee', 'displayName'),
                                    'priority': _g(d, 'fields', 'priority', 'name'), 'remote_updated': _g(d, 'fields', 'updated')}},
    'azure_devops': {'label': 'Azure DevOps', 'hosts': ('dev.azure.com',), 'match': re.compile(r'^https://dev\.azure\.com/([\w.-]+)/([^/]+)/_workitems/edit/(\d+)/?$'), 'request': _azure,
                     'snapshot': lambda d: {'title': _g(d, 'fields', 'System.Title'), 'status': _g(d, 'fields', 'System.State'), 'assignee': _g(d, 'fields', 'System.AssignedTo', 'displayName'),
                                            'priority': str(_g(d, 'fields', 'Microsoft.VSTS.Common.Priority')), 'remote_updated': _g(d, 'fields', 'System.ChangedDate')}},
}
COLUMNS = ('id', 'owner_id', 'tracker', 'issue_key', 'url', 'title', 'status', 'assignee', 'priority', 'remote_updated', 'snapshot_at', 'last_error', 'link_kind', 'link_id', 'created_at')


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def recognise(url: str, extra_hosts: tuple[str, ...] = ()) -> tuple[str, dict[str, Any]]:
    """The tracker and the request for an issue's web address: ``(provider id, {key, api, headers})``. Refuses what no provider declares."""
    text = str(url or '').strip()
    parts = urllib.parse.urlsplit(text)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise WorkStoreError('Give the issue\'s https web address, without a query or fragment.')
    for pid, p in PROVIDERS.items():
        m = p['match'].match(text)
        if m and _host_ok(parts.hostname, p['hosts'], extra_hosts):
            return pid, p['request'](text, m)
    raise WorkStoreError('That is not the address of an issue on a tracker this version reads (GitHub Issues, GitLab Issues, Jira Cloud, Azure DevOps).')


def _host_ok(host: str, declared: tuple[str, ...], extra: tuple[str, ...]) -> bool:
    host = host.lower()
    for allowed in (*declared, *extra):
        allowed = allowed.lower()
        if host == allowed or (allowed.startswith('*.') and host.endswith(allowed[1:]) and host != allowed[2:]):
            return True
    return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def http_get(url: str, headers: Mapping[str, str], *, timeout: int = TIMEOUT, limit: int = MAX_BYTES) -> dict[str, Any]:
    """One GET, https only, no redirect, at most ``limit`` bytes; the parsed JSON. Raises ``WorkStoreError`` with a short reason (never the body)."""
    if not url.startswith('https://'):
        raise WorkStoreError('Only https addresses are read.')
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, headers={**headers, 'User-Agent': 'robin-project-manager'}, method='GET')
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(limit + 1)
    except urllib.error.HTTPError as error:
        if error.code in (301, 302, 303, 307, 308):
            raise WorkStoreError('The tracker redirected the request, which is not followed.') from None
        raise WorkStoreError({401: 'The issue is not readable without signing in.', 403: 'The issue is not readable without signing in.', 404: 'The issue was not found.', 429: 'The tracker asked to slow down.'}.get(error.code, 'The tracker answered %d.' % error.code)) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise WorkStoreError('The tracker could not be reached.') from None
    if len(raw) > limit:
        raise WorkStoreError('The tracker\'s answer is too large.')
    try:
        data = json.loads(raw)
    except ValueError:
        raise WorkStoreError('The tracker\'s answer could not be read.') from None
    if not isinstance(data, dict):
        raise WorkStoreError('The tracker\'s answer could not be read.')
    return data


class TrackerLinks(_Scoped):
    kind = 'work_item'

    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None, access=None, fetch: Callable[..., dict] | None = None,
                 extra_hosts: tuple[str, ...] = (), refresh_minutes: int = REFRESH_MINUTES):
        self.store = store or WorkStore()
        self._clock = clock or _now
        self.access = access
        self._fetch = fetch or http_get
        self.extra_hosts = tuple(extra_hosts)
        self.refresh_minutes = refresh_minutes

    def _present(self, row) -> dict[str, Any]:
        item = dict(zip(COLUMNS, row))
        item['tracker_label'] = PROVIDERS.get(item['tracker'], {}).get('label', item['tracker'])
        item['stale'] = self._stale(item['snapshot_at'])
        return item

    def _stale(self, snapshot_at: str) -> bool:
        if not snapshot_at:
            return True
        try:
            then = datetime.strptime(snapshot_at, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
            now = datetime.strptime(self._clock(), '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        except ValueError:
            return True
        return now - then > timedelta(minutes=2 * self.refresh_minutes)

    def _row(self, conn, user_id, link_id, need='view'):
        found = conn.execute(f'SELECT {", ".join(COLUMNS)} FROM tracker_link WHERE id = ?', (str(link_id),)).fetchone()
        if found is None:
            raise WorkStoreNotFound('That tracker link was not found.')
        if int(found[1]) != int(user_id):
            if self.access is None:
                raise WorkStoreNotFound('That tracker link was not found.')
            self.access.require(user_id, 'work_item', '*', found[1], need)
        return found

    def list(self, user_id, *, link_kind=None, link_id=None) -> list[dict[str, Any]]:
        owners = self._owners(user_id)
        clause, values = [f'owner_id IN ({self._marks(owners)})'], list(owners)
        if link_kind:
            clause += ['link_kind = ?', 'link_id = ?']
            values += [link_kind, str(link_id or '')]
        rows = self.store.run(lambda c: c.execute(f'SELECT {", ".join(COLUMNS)} FROM tracker_link WHERE {" AND ".join(clause)} ORDER BY created_at, id', tuple(values)).fetchall())
        return [self._present(r) for r in rows]

    def _read(self, tracker: str, request: Mapping[str, Any]) -> dict[str, str]:
        data = self._fetch(request['api'], request['headers'])
        snap = PROVIDERS[tracker]['snapshot'](data)
        return {k: str(v)[:500] for k, v in snap.items()}

    def link(self, user_id, url, *, link_kind='', link_id='', owner_id=None) -> dict[str, Any]:
        """Link an issue by its web address and read it once. If it cannot be read the link is still kept (with the reason), so the address is not lost."""
        if link_kind not in LINK_KINDS:
            raise WorkStoreError('A link is to one of: %s.' % ', '.join(k for k in LINK_KINDS if k))
        if bool(link_kind) != bool(link_id):
            raise WorkStoreError('Give both the kind and the id of what it is linked to, or neither.')
        tracker, request = recognise(url, self.extra_hosts)
        owner = self._owner_for_write(user_id, owner_id)
        now = self._clock()
        snap, error = {'title': '', 'status': '', 'assignee': '', 'priority': '', 'remote_updated': ''}, ''
        try:
            snap, at = self._read(tracker, request), now
        except WorkStoreError as problem:
            error, at = str(problem)[:300], ''
        row = (str(uuid7()), owner, tracker, request['key'], str(url).strip()[:500], snap['title'], snap['status'], snap['assignee'], snap['priority'], snap['remote_updated'], at, error,
               link_kind, str(link_id)[:200], now)

        def write(conn):
            if conn.execute('SELECT 1 FROM tracker_link WHERE owner_id = ? AND tracker = ? AND issue_key = ? AND link_kind = ? AND link_id = ?', (owner, tracker, request['key'], link_kind, str(link_id))).fetchone():
                raise WorkStoreError('That issue is already linked there.')
            conn.execute(f'INSERT INTO tracker_link ({", ".join(COLUMNS)}) VALUES ({", ".join("?" * len(COLUMNS))})', row)
        self.store.run(write, write=True)
        return self._present(row)

    def refresh(self, user_id, link_id) -> dict[str, Any]:
        """Read the issue again. A failure keeps the last snapshot and records why; it is not raised, so one tracker being down does not stop the rest."""
        found = self.store.run(lambda c: self._row(c, user_id, link_id, 'edit'))
        item = self._present(found)
        try:
            tracker, request = recognise(item['url'], self.extra_hosts)
            snap = self._read(tracker, request)
            values = (snap['title'], snap['status'], snap['assignee'], snap['priority'], snap['remote_updated'], self._clock(), '', item['id'])
            self.store.run(lambda c: c.execute('UPDATE tracker_link SET title = ?, status = ?, assignee = ?, priority = ?, remote_updated = ?, snapshot_at = ?, last_error = ? WHERE id = ?', values), write=True)
        except WorkStoreError as problem:
            self.store.run(lambda c: c.execute('UPDATE tracker_link SET last_error = ? WHERE id = ?', (str(problem)[:300], item['id'])), write=True)
        return self._present(self.store.run(lambda c: self._row(c, user_id, link_id)))

    def refresh_all(self, user_id, *, only_stale=False) -> dict[str, int]:
        done = failed = 0
        for item in self.list(user_id):
            if only_stale and not item['stale']:
                continue
            after = self.refresh(user_id, item['id'])
            failed, done = (failed + 1, done) if after['last_error'] else (failed, done + 1)
        return {'refreshed': done, 'failed': failed}

    def unlink(self, user_id, link_id) -> dict[str, Any]:
        def write(conn):
            self._row(conn, user_id, link_id, 'edit')
            conn.execute('DELETE FROM tracker_link WHERE id = ?', (str(link_id),))
        self.store.run(write, write=True)
        return {'unlinked': str(link_id)}
