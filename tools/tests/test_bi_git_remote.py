##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Clone, pull and push of job repositories: real repositories on disk, and the rules about addresses, credentials and force."""
import os
import subprocess
from pathlib import Path

import pytest

from pgadmin.cdeadmin.bi_jobs import git_store as g
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError

JOB = '0b8c7f10-1111-4222-8333-444455556666'
REAL_RUN = subprocess.run                                  # the tests that fake subprocess.run for the module still need a real one


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def origin(tmp_path):
    """A bare repository standing in for the remote, with one commit on main."""
    bare = tmp_path / 'origin.git'
    subprocess.run(['git', 'init', '--bare', '--initial-branch', 'main', str(bare)], capture_output=True, check=True)
    seed = tmp_path / 'seed'
    seed.mkdir()
    subprocess.run(['git', 'init', '--initial-branch', 'main', str(seed)], capture_output=True, check=True)
    g.commit_file(seed, 'jobs/first.sbnd', b'one\n', subject='first', trailers={}, author='seed')
    git(seed, 'push', str(bare), 'main')
    return bare


def remote_of(path):
    return g.validate_remote(str(path))


# ---- addresses -----------------------------------------------------------------------------------------------------------
def test_only_https_addresses_and_repository_folders_are_remotes(tmp_path):
    ok = g.validate_remote('HTTPS://Git.Example.com:8443/team/jobs.git')
    assert ok == {'kind': 'https', 'url': 'https://git.example.com:8443/team/jobs.git', 'host': 'git.example.com'}
    spaced = tmp_path / 'my repos'
    spaced.mkdir()
    assert g.validate_remote(str(spaced)) == {'kind': 'local', 'url': str(spaced), 'host': None}
    for bad in ('http://git.example.com/a.git', 'ssh://git@example.com/a.git', 'git@example.com:team/a.git', 'git://example.com/a.git', 'file:///srv/a.git',
                'ext::sh -c "touch /tmp/x"', '-oProxyCommand=evil', '--upload-pack=evil', 'relative/path', '', '   ', 'https://u:pw@example.com/a.git',
                'https://tok@example.com/a.git', 'https://example.com', 'https://example.com/a.git?x=1', 'https://example.com/a b.git',
                'https://exa mple.com/a.git', 'https://example.com:99999/a.git', 'https://example.com/a\x00.git', 'ftp://example.com/a.git'):
        with pytest.raises(BIJobError):
            g.validate_remote(bad)
    with pytest.raises(BIJobError, match='does not exist'):
        g.validate_remote(str(tmp_path / 'missing'))
    assert g.validate_remote(str(tmp_path / 'missing'), must_exist=False)['kind'] == 'local'


def test_the_remote_is_a_git_setting_checked_when_it_is_saved():
    assert g.normalize_settings({'remote': 'https://Example.com/a.git'}) == {'remote': 'https://example.com/a.git'}
    assert g.normalize_settings({'remote': ''}) == {'remote': ''} and g.DEFAULTS['remote'] == ''
    with pytest.raises(BIJobError):
        g.normalize_settings({'remote': 'ssh://example.com/a.git'})


# ---- clone, pull, push on real repositories -------------------------------------------------------------------------------
def test_clone_pull_and_push_move_commits_between_repositories(origin, tmp_path):
    remote = remote_of(origin)
    a = Path(g.clone(remote, tmp_path / 'a', 'main')['repository'])
    b = Path(g.clone(remote, tmp_path / 'b', 'main')['repository'])
    assert (a / 'jobs' / 'first.sbnd').read_bytes() == b'one\n' and git(a, 'symbolic-ref', '--short', 'HEAD') == 'main'
    g.commit_file(a, f'jobs/{JOB}.sbnd', b'job\n', subject='job: one', trailers={'Job-Status': 'WIP'}, author='a')
    assert g.push(a, remote, 'main')['state'] == 'pushed'
    assert g.push(a, remote, 'main')['state'] == 'current'                                     # nothing new to send
    pulled = g.pull(b, remote, 'main')
    assert pulled['state'] == 'updated' and pulled['before'] != pulled['after'] and (b / 'jobs' / f'{JOB}.sbnd').read_bytes() == b'job\n'
    assert g.pull(b, remote, 'main')['state'] == 'current'
    assert g.history(b, f'jobs/{JOB}.sbnd')[0]['status'] == 'WIP'                                # the commit trailers travelled with it


def test_a_push_is_never_forced_and_a_diverged_pull_changes_nothing(origin, tmp_path):
    remote = remote_of(origin)
    a = Path(g.clone(remote, tmp_path / 'a', 'main')['repository'])
    b = Path(g.clone(remote, tmp_path / 'b', 'main')['repository'])
    g.commit_file(a, 'jobs/a.sbnd', b'from a\n', subject='a', trailers={}, author='a')
    g.push(a, remote, 'main')
    tip = git(origin, 'rev-parse', 'main')
    g.commit_file(b, 'jobs/b.sbnd', b'from b\n', subject='b', trailers={}, author='b')
    with pytest.raises(BIJobError, match='pull first, then push'):
        g.push(b, remote, 'main')
    assert git(origin, 'rev-parse', 'main') == tip                                             # the remote's history is untouched
    mine = git(b, 'rev-parse', 'HEAD')
    with pytest.raises(BIJobError, match='never merges or rewrites history') as caught:
        g.pull(b, remote, 'main')                                                              # diverged: fast-forward only, so it stops
    assert 'hint' not in str(caught.value) and 'rebase' not in str(caught.value)                # none of Git's advice to merge or rebase
    assert git(b, 'rev-parse', 'HEAD') == mine and (b / 'jobs' / 'b.sbnd').exists() and not (b / 'jobs' / 'a.sbnd').exists()


def test_clone_refuses_a_busy_or_relative_destination_and_a_missing_branch(origin, tmp_path):
    remote = remote_of(origin)
    busy = tmp_path / 'busy'
    busy.mkdir()
    (busy / 'x').write_text('x')
    with pytest.raises(BIJobError, match='already exists and is not empty'):
        g.clone(remote, busy, 'main')
    with pytest.raises(BIJobError, match='full path'):
        g.clone(remote, Path('relative'), 'main')
    with pytest.raises(BIJobError, match='git clone failed'):
        g.clone(remote, tmp_path / 'c', 'no-such-branch')
    empty = tmp_path / 'empty'
    empty.mkdir()
    assert g.clone(remote, empty, 'main')['commit']                                            # an existing empty folder is fine


def test_hooks_of_the_cloned_repository_never_run_and_the_users_git_config_is_ignored(origin, tmp_path, monkeypatch):
    remote = remote_of(origin)
    a = Path(g.clone(remote, tmp_path / 'a', 'main')['repository'])
    hook = a / '.git' / 'hooks' / 'post-merge'
    hook.parent.mkdir(parents=True, exist_ok=True)          # a clone made with an empty template has no hooks folder
    hook.write_text(f'#!/bin/sh\necho ran > "{tmp_path}/hook-marker"\n')
    hook.chmod(0o755)
    seed = Path(g.clone(remote, tmp_path / 's', 'main')['repository'])
    g.commit_file(seed, 'jobs/n.sbnd', b'n\n', subject='n', trailers={}, author='s')
    g.push(seed, remote, 'main')
    hostile = tmp_path / 'gitconfig'
    hostile.write_text(f'[url "{tmp_path}/nowhere/"]\n    insteadOf = {origin}\n[core]\n    hooksPath = {tmp_path}/other-hooks\n')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(hostile))
    monkeypatch.setenv('GIT_CONFIG_SYSTEM', str(hostile))
    assert g.pull(a, remote, 'main')['state'] == 'updated'                                     # the rewrite to a missing place was not applied
    assert not (tmp_path / 'hook-marker').exists()


# ---- what git may be asked to do, and how a credential travels -------------------------------------------------------------
@pytest.mark.parametrize('sub', ['fetch', 'remote', 'config', 'checkout', 'reset', 'clean', 'submodule', 'merge', 'rebase'])
def test_only_clone_pull_push_and_ls_remote_may_reach_another_repository(origin, tmp_path, sub):
    with pytest.raises(BIJobError, match='not a permitted operation'):
        g._net(tmp_path, remote_of(origin), sub)
    assert g.NETWORK == {'clone', 'pull', 'push', 'ls-remote'}


class Capture:
    """Stands in for subprocess.run so the command line, environment and helper script can be inspected."""

    def __init__(self, returncode=0, stdout='', stderr=''):
        self.calls, self.result = [], subprocess.CompletedProcess([], returncode, stdout, stderr)

    def __call__(self, command, **kw):
        helper = kw['env'].get('GIT_ASKPASS')
        self.calls.append({'command': command, 'env': dict(kw['env']), 'helper_exists': bool(helper) and Path(helper).exists(),
                           'helper_text': Path(helper).read_text() if helper and Path(helper).exists() else None, 'cwd': kw['cwd']})
        return self.result


def https():
    return {'kind': 'https', 'url': 'https://git.example.com/team/jobs.git', 'host': 'git.example.com'}


@pytest.mark.skipif(os.name == 'nt', reason='the prompt helper is a shell script')
def test_a_credential_reaches_git_only_through_the_environment_of_that_one_command(monkeypatch, tmp_path):
    cap = Capture()
    monkeypatch.setattr(g.subprocess, 'run', cap)
    g._net(tmp_path, https(), 'push', '--', 'https://git.example.com/team/jobs.git', 'main:refs/heads/main', credential={'username': 'dalton', 'secret': 'S3CRET-TOKEN'})
    call = cap.calls[0]
    assert 'S3CRET-TOKEN' not in ' '.join(call['command']) and call['env']['SR_GIT_SECRET'] == 'S3CRET-TOKEN' and call['env']['SR_GIT_USERNAME'] == 'dalton'
    assert call['helper_exists'] and 'S3CRET-TOKEN' not in call['helper_text']                    # the secret is never written into the helper
    assert not Path(call['env']['GIT_ASKPASS']).exists() and not Path(call['env']['GIT_ASKPASS']).parent.exists()   # and the helper is gone afterwards


@pytest.mark.skipif(os.name == 'nt', reason='the prompt helper is a shell script')
def test_the_prompt_helper_answers_for_the_expected_host_only(monkeypatch, tmp_path):
    cap = Capture()
    monkeypatch.setattr(g.subprocess, 'run', cap)
    g._net(tmp_path, https(), 'pull', credential={'username': 'dalton', 'secret': 'S3CRET'})
    text = cap.calls[0]['helper_text']
    script = tmp_path / 'askpass.sh'
    script.write_text(text)
    script.chmod(0o700)

    def ask(prompt, host='git.example.com'):
        return REAL_RUN([str(script), prompt], capture_output=True, text=True,
                              env={'PATH': os.environ['PATH'], 'SR_GIT_HOST': host, 'SR_GIT_USERNAME': 'dalton', 'SR_GIT_SECRET': 'S3CRET'})
    assert ask("Username for 'https://git.example.com': ").stdout == 'dalton\n'
    assert ask("Password for 'https://dalton@git.example.com': ").stdout == 'S3CRET\n'
    other = ask("Password for 'https://evil.example.org': ")
    assert other.returncode != 0 and other.stdout == ''                                         # a rewritten address gets nothing


def test_git_runs_with_only_the_protocol_it_needs_and_no_user_or_system_configuration(monkeypatch, tmp_path):
    cap = Capture()
    monkeypatch.setattr(g.subprocess, 'run', cap)
    g._net(tmp_path, https(), 'pull', '--ff-only')
    command, env = cap.calls[0]['command'], cap.calls[0]['env']
    for option in ('protocol.allow=never', 'protocol.https.allow=always', 'credential.helper=', 'http.followRedirects=false', 'transfer.fsckObjects=true'):
        assert option in command, option
    assert 'protocol.file.allow=always' not in command and env['GIT_CONFIG_GLOBAL'] == os.devnull and env['GIT_CONFIG_NOSYSTEM'] == '1'
    assert env['GIT_TERMINAL_PROMPT'] == '0' and 'GIT_ASKPASS' in env and not env['GIT_ASKPASS']                # no credential: nothing is offered
    local = {'kind': 'local', 'url': str(tmp_path), 'host': None}
    g._net(tmp_path, local, 'pull', '--ff-only')
    assert 'protocol.file.allow=always' in cap.calls[1]['command'] and 'protocol.https.allow=always' not in cap.calls[1]['command']


def test_push_names_its_branch_and_uses_no_force_or_mirror_option(monkeypatch, tmp_path):
    cap = Capture(stdout='To x\n*\trefs/heads/main:refs/heads/main\t[new branch]\nDone\n')
    monkeypatch.setattr(g.subprocess, 'run', cap)
    monkeypatch.setattr(g, '_git', lambda *a, **k: subprocess.CompletedProcess([], 0, 'abc\n', ''))
    assert g.push(tmp_path, https(), 'main', credential={'username': 'u', 'secret': 's'})['state'] == 'pushed'
    command = cap.calls[0]['command']
    assert command[-2:] == ['https://git.example.com/team/jobs.git', 'main:refs/heads/main']
    for word in ('--force', '-f', '--force-with-lease', '--mirror', '--all', '--tags', '--delete', '--prune'):
        assert word not in command, word
    assert g.push(tmp_path, https(), 'main') and True
    cap.result = subprocess.CompletedProcess([], 0, '=\trefs/heads/main:refs/heads/main\t[up to date]\n', '')
    assert g.push(tmp_path, https(), 'main')['state'] == 'current'


def test_an_error_never_repeats_the_credential(monkeypatch, tmp_path):
    cap = Capture(returncode=128, stderr="fatal: Authentication failed for 'https://git.example.com/' using S3CRET-TOKEN")
    monkeypatch.setattr(g.subprocess, 'run', cap)
    with pytest.raises(BIJobError) as caught:
        g._net(tmp_path, https(), 'pull', credential={'username': 'u', 'secret': 'S3CRET-TOKEN'})
    assert 'S3CRET-TOKEN' not in str(caught.value) and '***' in str(caught.value)
