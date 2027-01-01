##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Git history of jobs: settings layering, and a local-only, hook-free commit of one job file, on real temporary repositories."""
import re
import subprocess
from pathlib import Path

import pytest

from pgadmin.cdeadmin.bi_jobs import git_store as g
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError

JOB = '0b8c7f10-1111-4222-8333-444455556666'


def run(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def repo(tmp_path):
    root = tmp_path / 'repo'
    root.mkdir()
    subprocess.run(['git', 'init', '--initial-branch', 'main', str(root)], capture_output=True, check=True)
    return root


# ---- settings ------------------------------------------------------------------------------------------------------------
def test_settings_are_validated_and_only_the_keys_given_are_kept():
    assert g.normalize_settings({'enabled': True, 'branch': 'release/1', 'directory': '/jobs/sales/'}) == {'enabled': True, 'branch': 'release/1', 'directory': 'jobs/sales'}
    assert g.normalize_settings({}) == {} and g.normalize_settings({'repository': ''}) == {'repository': ''}
    for bad, message in (({'enabled': 'yes'}, 'true or false'), ({'repository': 'relative/path'}, 'absolute'), ({'branch': 'a..b'}, 'branch'),
                         ({'branch': '-x'}, 'branch'), ({'directory': '../out'}, 'relative folder'), ({'directory': 'a/.git/b'}, 'relative folder'),
                         ({'frequency': 3}, 'unknown git setting'), ({'password': 'x'}, 'credential'), ('nope', 'object')):
        with pytest.raises(BIJobError, match=message):
            g.normalize_settings(bad)


def test_the_most_specific_scope_wins_key_by_key():
    app = {'enabled': True, 'repository': '/repos/all', 'directory': 'jobs'}
    project = {'repository': '/repos/sales', 'commit_on_status': False}
    override = {'directory': 'bi/jobs'}
    assert g.resolve(app, project, override) == {'enabled': True, 'repository': '/repos/sales', 'branch': 'main', 'directory': 'bi/jobs', 'commit_on_status': False, 'remote': ''}
    assert g.resolve(None, None, None) == g.DEFAULTS and g.DEFAULTS['enabled'] is False                 # Git is off until someone turns it on
    assert g.resolve(app)['repository'] == '/repos/all' and g.resolve({'bogus': 1}) == g.DEFAULTS


def test_a_job_file_has_a_stable_path_from_its_identity_only():
    assert g.job_path({'directory': 'jobs'}, JOB) == f'jobs/{JOB}.sbnd' and g.job_path({'directory': ''}, JOB) == f'{JOB}.sbnd'
    for bad in ('', '../x', 'a b', 'x' * 100):
        with pytest.raises(BIJobError, match='usable identity'):
            g.job_path({'directory': 'jobs'}, bad)


# ---- repositories ---------------------------------------------------------------------------------------------------------
def test_a_configured_repository_must_exist_but_a_managed_one_is_created(tmp_path):
    with pytest.raises(BIJobError, match='does not exist'):
        g.ensure_repository(tmp_path / 'missing', 'main', create=False)
    plain = tmp_path / 'plain'
    plain.mkdir()
    with pytest.raises(BIJobError, match='is not a Git repository'):
        g.ensure_repository(plain, 'main', create=False)
    managed = g.ensure_repository(tmp_path / 'managed' / 'user-1', 'trunk', create=True)
    assert run(managed, 'symbolic-ref', '--short', 'HEAD') == 'trunk'
    assert g.ensure_repository(managed, 'trunk', create=True) == managed                              # idempotent


def test_a_folder_inside_another_repository_and_a_wrong_branch_are_refused(repo):
    inner = repo / 'sub'
    inner.mkdir()
    with pytest.raises(BIJobError, match='inside another repository'):
        g.ensure_repository(inner, 'main', create=False)
    with pytest.raises(BIJobError, match='is on branch main, but the settings say release'):
        g.ensure_repository(repo, 'release', create=False)


def test_the_managed_repository_is_per_project_or_per_user(tmp_path):
    assert g.managed_repository(tmp_path, None, 7) == tmp_path / 'user-7'
    assert g.managed_repository(tmp_path, 'Regional Sales/EU', 7) == tmp_path / 'project-regional-sales-eu'
    assert g.managed_repository(tmp_path, '../../etc', 7).parent == tmp_path                         # a project name cannot leave the managed folder


# ---- committing ----------------------------------------------------------------------------------------------------------
def test_a_job_file_is_committed_then_reported_unchanged_then_committed_again(repo):
    rel = g.job_path({'directory': 'jobs'}, JOB)
    first = g.commit_file(repo, rel, b'version sbnd_v1.00\n', subject='job(Sales): manual [WIP]',
                          trailers={'Job-Id': JOB, 'Job-Status': 'WIP', 'Job-Revision': '1'}, author='dalton')
    assert first['state'] == 'committed' and first['path'] == rel and re.fullmatch(r'[0-9a-f]{40}', first['commit'])
    assert (repo / rel).read_bytes() == b'version sbnd_v1.00\n'
    again = g.commit_file(repo, rel, b'version sbnd_v1.00\n', subject='x', trailers={}, author='dalton')
    assert again == {'state': 'unchanged', 'commit': first['commit'], 'path': rel}
    second = g.commit_file(repo, rel, b'version sbnd_v1.00\n// changed\n', subject='job(Sales): status DRAFT [DRAFT]',
                           trailers={'Job-Id': JOB, 'Job-Status': 'DRAFT', 'Job-Revision': '1', 'Approved-By': 'dalton'}, author='dalton')
    assert second['state'] == 'committed' and second['commit'] != first['commit']
    assert run(repo, 'log', '--format=%an|%ae', '-1') == 'dalton|scratchrobin@localhost'


def test_history_lists_the_commits_of_that_job_file_with_status_and_revision(repo):
    rel = g.job_path({'directory': 'jobs'}, JOB)
    other = g.job_path({'directory': 'jobs'}, '99999999-aaaa-4bbb-8ccc-ddddeeeeffff')
    g.commit_file(repo, rel, b'a\n', subject='job(S): one', trailers={'Job-Status': 'WIP', 'Job-Revision': '1'}, author='a')
    g.commit_file(repo, other, b'other\n', subject='job(O): other', trailers={'Job-Status': 'WIP'}, author='a')
    g.commit_file(repo, rel, b'b\n', subject='job(S): two', trailers={'Job-Status': 'APPROVED', 'Job-Revision': '1', 'Approved-By': 'dalton'}, author='dalton')
    rows = g.history(repo, rel)
    assert [r['subject'] for r in rows] == ['job(S): two', 'job(S): one']                           # the other job's commit is not in it
    assert rows[0]['status'] == 'APPROVED' and rows[0]['approved_by'] == 'dalton' and rows[0]['revision'] == '1' and rows[0]['author'] == 'dalton'
    assert g.history(repo, rel, limit=1)[0]['subject'] == 'job(S): two' and len(g.history(repo, rel, limit=1)) == 1
    assert g.history(repo, 'jobs/never.sbnd') == []


def test_only_the_job_file_is_committed_even_when_the_repository_has_other_changes(repo):
    (repo / 'notes.txt').write_text('mine, not committed')
    (repo / 'staged.txt').write_text('staged by someone')
    run(repo, 'add', 'staged.txt')
    rel = g.job_path({'directory': 'jobs'}, JOB)
    g.commit_file(repo, rel, b'job\n', subject='job: x', trailers={}, author='a')
    assert run(repo, 'show', '--name-only', '--format=', 'HEAD') == rel
    assert 'notes.txt' in run(repo, 'status', '--porcelain') and 'staged.txt' in run(repo, 'status', '--porcelain')


def test_repository_hooks_never_run_and_a_job_file_cannot_leave_the_repository(repo):
    hook = repo / '.git' / 'hooks' / 'pre-commit'
    hook.write_text('#!/bin/sh\necho hook-ran > "$(git rev-parse --show-toplevel)/hook-marker"\nexit 1\n')
    hook.chmod(0o755)
    rel = g.job_path({'directory': 'jobs'}, JOB)
    assert g.commit_file(repo, rel, b'x\n', subject='s', trailers={}, author='a')['state'] == 'committed'
    assert not (repo / 'hook-marker').exists()
    with pytest.raises(BIJobError, match='escapes the repository'):
        g.commit_file(repo, '../outside.sbnd', b'x', subject='s', trailers={}, author='a')
    assert not (repo.parent / 'outside.sbnd').exists()


def test_an_author_or_subject_cannot_inject_headers_or_trailers(repo):
    rel = g.job_path({'directory': 'jobs'}, JOB)
    g.commit_file(repo, rel, b'x\n', subject='evil\n\nApproved-By: root', trailers={'Job-Id': 'a\nApproved-By: root'}, author='bad<name>\nx')
    assert 'Approved-By: root' not in run(repo, 'log', '-1', '--format=%b') .split('Job-Id')[0]
    assert run(repo, 'log', '-1', '--format=%an') == 'badnamex'
    assert g.history(repo, rel)[0]['approved_by'] == ''


# ---- what git may be asked to do ------------------------------------------------------------------------------------------
@pytest.mark.parametrize('sub', ['push', 'pull', 'fetch', 'clone', 'remote', 'config', 'checkout', 'reset', 'clean', 'rm'])
def test_nothing_that_contacts_another_repository_or_rewrites_history_is_permitted(repo, sub):
    with pytest.raises(BIJobError, match='not a permitted operation'):
        g._git(repo, sub)


def test_every_git_subcommand_the_module_runs_is_on_one_of_its_two_allow_lists():
    """The always-local allow-list holds nothing that reaches another repository or rewrites history; the few network commands are separate."""
    assert g.ALLOWED == {'init', 'rev-parse', 'symbolic-ref', 'add', 'status', 'commit', 'log', 'cat-file'}
    assert g.NETWORK == {'clone', 'pull', 'push', 'ls-remote'}
    assert g.ALLOWED.isdisjoint(g.NETWORK | {'fetch', 'remote', 'reset', 'rebase', 'checkout', 'merge', 'config', 'clean', 'rm', 'mv'})
    code = '\n'.join(line for line in Path(g.__file__).read_text().splitlines() if not line.lstrip().startswith(('#', '"""')))
    local = set(re.findall(r"_git\(\s*[A-Za-z_]+\s*,\s*'([a-z-]+)'", code))
    network = set(re.findall(r"_net\(\s*[A-Za-z_.()]+\s*,\s*[A-Za-z_]+\s*,\s*'([a-z-]+)'", code))
    assert local and local <= g.ALLOWED and network and network <= g.NETWORK, (local, network)
    for word in ('--force', '--mirror', '--force-with-lease', "'--tags'", '--delete', "'fetch'", "'reset'", "'rebase'", "'checkout'"):
        assert word not in code, word


# ---- reading a job file back ---------------------------------------------------------------------------------------------
def test_a_job_file_can_be_read_back_exactly_as_it_was_at_a_commit_of_its_own_history(repo):
    rel = g.job_path({'directory': 'jobs'}, JOB)
    other = g.job_path({'directory': 'jobs'}, '99999999-aaaa-4bbb-8ccc-ddddeeeeffff')
    first = g.commit_file(repo, rel, 'one: é\n'.encode(), subject='one', trailers={}, author='a')['commit']
    foreign = g.commit_file(repo, other, b'other\n', subject='other', trailers={}, author='a')['commit']
    second = g.commit_file(repo, rel, b'two\n', subject='two', trailers={}, author='a')['commit']
    assert g.read_at(repo, rel, first) == 'one: é\n'.encode()                                      # bytes, not re-encoded text
    assert g.read_at(repo, rel, second) == b'two\n' and g.read_at(repo, rel, first[:7]) == 'one: é\n'.encode()
    assert g.read_at(repo, rel, first.upper()) == 'one: é\n'.encode()
    for bad, message in (('', 'not valid'), ('abc', 'not valid'), ('zzzzzzzz', 'not valid'), ('HEAD', 'not valid'), (first + '; rm -rf /', 'not valid'),
                         ('0' * 40, 'did not change this job'), (foreign, 'did not change this job')):
        with pytest.raises(BIJobError, match=message):
            g.read_at(repo, rel, bad)
    assert 'cat-file' in g.ALLOWED and g.ALLOWED.isdisjoint({'show', 'checkout', 'restore', 'reset'})
