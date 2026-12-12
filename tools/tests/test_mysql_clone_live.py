"""UT-08 verification: MySQL CLONE as the native physical route, live (docs/UT-08_MYSQL_CLONE_AND_MARIADB_UPGRADE.md).

Uses two disposable servers (the same ones as the UT-07 suite plus one recipient):

    docker run -d --rm --name ut07-target-mysql -e MYSQL_ROOT_PASSWORD=ut07target -p 127.0.0.1:56010:3306 \
        mysql:9.7.0 --gtid-mode=ON --enforce-gtid-consistency=ON --log-bin=binlog --server-id=77
    docker run -d --rm --name ut08-recipient -e MYSQL_ROOT_PASSWORD=ut08rec -p 127.0.0.1:56012:3306 \
        mysql:9.7.0 --server-id=88

A missing server is reported "not run". Clone directories are created inside the containers and removed afterwards.
"""
import subprocess
import uuid

import pytest

from pgadmin.cdeadmin.providers.mysql_family import mysql_clone as mcl

mc = pytest.importorskip('mysql.connector')
DONOR = {'port': 56010, 'password': 'ut07target', 'container': 'ut07-target-mysql'}
RECIPIENT = {'port': 56012, 'password': 'ut08rec', 'container': 'ut08-recipient'}


def open_server(spec):
    try:
        connection = mc.connect(host='127.0.0.1', port=spec['port'], user='root', password=spec['password'],
                                autocommit=True)
    except Exception as error:
        pytest.skip('%s not reachable: not run (%s)' % (spec['container'], type(error).__name__))
    cursor = connection.cursor()
    try:
        cursor.execute("INSTALL PLUGIN clone SONAME 'mysql_clone.so'")
    except mc.Error:
        pass      # already installed
    cursor.close()
    return connection


def sql(connection, text, args=None):
    cursor = connection.cursor()
    cursor.execute(text, args)
    rows = cursor.fetchall() if cursor.with_rows else []
    cursor.close()
    return rows


def container(spec, command):
    return subprocess.run(['docker', 'exec', spec['container'], 'sh', '-c', command], capture_output=True, text=True)


@pytest.fixture
def donor():
    connection = open_server(DONOR)
    sql(connection, 'DROP DATABASE IF EXISTS ut08')
    sql(connection, 'CREATE DATABASE ut08')
    sql(connection, 'CREATE TABLE ut08.t (a INT PRIMARY KEY, b BLOB)')
    sql(connection, "INSERT INTO ut08.t VALUES (1, X'00ff'), (2, NULL)")
    yield connection
    sql(connection, 'DROP DATABASE IF EXISTS ut08')
    connection.close()


def test_local_clone_completes_and_the_clone_boots_with_the_data(donor):
    path = '/tmp/ut08_' + uuid.uuid4().hex[:8]
    mcl.configure(donor)
    source = mcl.capture(donor)
    assert source['clone_plugin']['state'] == 'ACTIVE'
    assert mcl.destination(donor, path, source) == len(path)
    record = {'options': {'destination': path, 'confirmation': path, 'timeout_seconds': 600}}
    try:
        mcl.clone_statement(donor, record)
        observed = mcl.observation(donor)
        assert observed['available'] and observed['status']['state'] == 'Completed'
        assert observed['status']['source'] == 'LOCAL INSTANCE'
        stages = {row['stage']: row['state'] for row in observed['progress']}
        assert stages['FILE COPY'] == stages['PAGE COPY'] == stages['REDO COPY'] == 'Completed'
        # the copied directory is a bootable data directory holding the table
        start = ('mysqld --datadir=%s --port=3399 --socket=%s/c.sock --mysqlx=OFF --user=mysql --server-id=99 '
                 '--pid-file=%s/c.pid --log-error=%s.err >/dev/null 2>&1 &' % (path, '/tmp', '/tmp', path))
        container(DONOR, start)
        out = ''
        for _ in range(30):
            result = container(DONOR, 'mysql -uroot -put07target -S /tmp/c.sock -N -e '
                                      '"select count(*), sum(b is null) from ut08.t" 2>/dev/null')
            if result.stdout.strip():
                out = result.stdout.strip()
                break
            subprocess.run(['sleep', '2'])
        assert out.split() == ['2', '1']
    finally:
        container(DONOR, 'kill $(cat /tmp/c.pid) 2>/dev/null; sleep 3; rm -rf %s %s.err /tmp/c.sock* /tmp/c.pid' % (path, path))


def test_cloning_onto_an_existing_directory_is_refused_by_the_server(donor):
    path = '/tmp/ut08_exists'
    container(DONOR, 'mkdir -p ' + path)
    try:
        mcl.configure(donor)
        with pytest.raises(mc.Error) as caught:
            mcl.clone_statement(donor, {'options': {'destination': path, 'confirmation': path}})
        assert caught.value.errno in (3707, 3708, 1007) or 'exist' in str(caught.value).lower()
    finally:
        container(DONOR, 'rm -rf ' + path)


def test_remote_clone_from_a_donor_with_tls_and_a_delegated_password(donor):
    recipient = open_server(RECIPIENT)
    ip = subprocess.run(['docker', 'inspect', DONOR['container'], '--format',
                         '{{.NetworkSettings.Networks.bridge.IPAddress}}'], capture_output=True, text=True).stdout.strip()
    path = '/tmp/ut08_remote_' + uuid.uuid4().hex[:8]
    try:
        sql(recipient, "SET GLOBAL clone_valid_donor_list=%s", (ip + ':3306',))
        mcl.configure(recipient)
        source = mcl.capture(recipient)
        assert source['clone_settings']['clone_valid_donor_list'] == ip + ':3306'
        selected = mcl.options({'destination': path, 'confirmation': path, 'timeout_seconds': 600,
                                'donor': {'server_id': 1, 'host': ip, 'port': 3306, 'require_ssl': True,
                                          'delegate_credentials': True}})
        record = {'options': selected, 'donor': {'username': 'root'}}
        system_charset = sql(recipient, 'SELECT @@character_set_system')[0][0]
        password = mcl.seal_password([DONOR['password']], system_charset)
        mcl.clone_statement(recipient, record, password)
        observed = mcl.observation(recipient)
        assert observed['status']['state'] == 'Completed'
        assert observed['status']['source'] == ip + ':3306'
        assert observed['status']['destination'].rstrip('/') == path
        assert container(RECIPIENT, 'ls %s/ut08' % path).stdout.split() == ['t.ibd']
    finally:
        container(RECIPIENT, 'rm -rf ' + path)
        recipient.close()


def test_option_and_policy_refusals_need_no_server():
    with pytest.raises(mcl.CloneError):
        mcl.options({'destination': '/tmp/x', 'confirmation': '/tmp/y'})
    with pytest.raises(mcl.CloneError):
        mcl.options({'destination': '/tmp/x', 'confirmation': '/tmp/x',
                     'donor': {'server_id': 1, 'host': 'h', 'port': 3306, 'require_ssl': True,
                               'delegate_credentials': False}})
    with pytest.raises(mcl.CloneError, match='hostname verification'):
        mcl.donor_policy({'ssl_verify_identity': True, 'user': 'u'}, {'require_ssl': True}, {'clone_settings': {}})
    with pytest.raises(mcl.CloneError, match='multiple'):
        mcl.donor_policy({'user': 'u', 'credential_references': {'database_password_2': 1}},
                         {'require_ssl': True}, {'clone_settings': {}})
