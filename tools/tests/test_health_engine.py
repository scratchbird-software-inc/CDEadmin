"""Health Reporter engine core: states, the plugin runner under HR-D9, the store, the scheduler and the export round trip.

Expected state behaviour is this project's reading of the public Nagios documentation; no real Nagios Core was run beside it."""
import os
import stat
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.health_reporter import commands, export, model, nagios_parse, nagios_resolve, state as st  # noqa: E402
from pgadmin.cdeadmin.health_reporter.engine import Engine  # noqa: E402
from pgadmin.cdeadmin.health_reporter.runner import Outcome, PluginRunner, parse_output  # noqa: E402

OBJECTS = r'''
define timeperiod {
    timeperiod_name  workdays
    monday           09:00-17:00
    january 1        00:00-00:00
    january 2        00:00-00:00
}
define command {
    command_name  check_it
    command_line  $USER1$/check_it -H $HOSTADDRESS$ -n $_HOSTNOTE$ $ARG1$ -p $USER2$
}
define host {
    name                 base
    register             0
    check_command        check_it!-w 1
    max_check_attempts   3
    check_interval       5
    retry_interval       1
    _NOTE                plain
}
define host {
    use        base
    host_name  gate
    address    192.0.2.1
}
define host {
    use        base
    host_name  web
    address    192.0.2.2
    parents    gate
    _NOTE      two words; $(touch /tmp/x)
}
define hostgroup {
    hostgroup_name  servers
    members         gate,web
}
define service {
    hostgroup_name       servers
    service_description  disk
    check_command        check_it!-w 80% -c 90%
    max_check_attempts   2
    retry_interval       1
    notes                kept \; as written
}
'''


def build(text=OBJECTS, options=None):
    parsed = nagios_parse.parse_objects(text, 'objects.cfg')
    resolved = nagios_resolve.resolve(parsed.definitions)
    assert not parsed.findings and not resolved.errors, parsed.findings + resolved.errors
    return parsed.definitions, model.build(resolved, options)


def run_states(results, max_attempts=3, **kwargs):
    current, seen = st.CheckState(), []
    for index, result in enumerate(results):
        current, events = st.apply_result(current, result, index * 60.0, max_attempts=max_attempts, **kwargs)
        seen.append((current.state, current.state_type, current.attempt, [e.kind for e in events]))
    return current, seen


def test_soft_then_hard_then_recovery():
    _, seen = run_states(['OK', 'CRITICAL', 'CRITICAL', 'CRITICAL', 'WARNING', 'OK'])
    assert [s[:3] for s in seen] == [('OK', 'HARD', 1), ('CRITICAL', 'SOFT', 1), ('CRITICAL', 'SOFT', 2), ('CRITICAL', 'HARD', 3),
                                     ('WARNING', 'HARD', 3), ('OK', 'HARD', 1)]
    assert 'hard' in seen[3][3] and 'recovery' in seen[5][3]


def test_recovery_before_hard_is_soft():
    _, seen = run_states(['OK', 'CRITICAL', 'OK', 'OK'])
    assert seen[2][:2] == ('OK', 'SOFT') and 'soft-recovery' in seen[2][3] and 'hard' not in seen[2][3]
    assert seen[3][:3] == ('OK', 'HARD', 1)


def test_flapping_starts_and_stops():
    current, seen = run_states(['OK', 'CRITICAL'] * 11, max_attempts=1)
    assert current.flapping and current.flap_percent > 90
    for index in range(25):
        current, events = st.apply_result(current, 'OK', 2000 + index, max_attempts=1)
        if not current.flapping:
            break
    assert not current.flapping and current.flap_percent < 20


def test_reachability_staleness_and_checks_off():
    assert st.reachability('DOWN', ['DOWN', 'UNREACHABLE']) == 'UNREACHABLE'
    assert st.reachability('DOWN', ['DOWN', 'UP']) == 'DOWN' and st.reachability('DOWN', []) == 'DOWN'
    heard, _ = run_states(['OK'])
    assert not st.is_stale(heard, 119, 60) and st.is_stale(heard, 121, 60)
    assert st.stale(heard, 200).state == 'UNKNOWN' and st.checks_off(heard, 200).state == 'UNKNOWN'


def test_model_expands_groups_inheritance_and_periods():
    _, config = build()
    assert sorted(config.checks) == ['host:gate', 'host:web', 'service:gate/disk', 'service:web/disk']
    assert config.checks['host:web'].interval == 300 and config.checks['host:web'].max_attempts == 3
    period = config.periods['workdays']
    assert period.days == {'monday': [(540, 1020)]}
    # Both date rules survive parsing, and the engine says it does not apply them.
    assert sum(f.code == 'period-exception-not-applied' for f in config.findings) == 2
    monday_noon = time.mktime((2026, 12, 7, 12, 0, 0, 0, 0, -1))
    assert model.in_period(config.periods, 'workdays', monday_noon)
    assert not model.in_period(config.periods, 'workdays', monday_noon + 86400)
    assert model.next_in_period(config.periods, 'workdays', monday_noon + 86400) == monday_noon + 7 * 86400 - 3 * 3600


@pytest.fixture
def plugins(tmp_path):
    folder = tmp_path / 'plugins'
    folder.mkdir()

    def make(name, body, where=folder):
        path = where / name
        path.write_text('#!%s\n%s\n' % (sys.executable, body))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return str(path)
    return folder, make


def test_runner_is_off_by_default_and_confined_to_its_folders(plugins, tmp_path):
    folder, make = plugins
    inside = make('check_ok', 'print("fine")')
    outside = make('check_out', 'print("fine")', tmp_path)
    os.symlink(outside, folder / 'sneaky')
    assert PluginRunner(folders=[str(folder)]).run(inside, {}).output.endswith('command execution is off.')
    runner = PluginRunner(enabled=True, folders=[str(folder)])
    assert runner.run(inside, {}).state == 'OK'
    for command in (outside, str(folder / 'sneaky'), str(folder / '..' / 'check_out'), 'check_ok', inside + ' | mail x',
                    inside + ' > /tmp/x'):
        refused = runner.run(command, {})
        assert refused.state == 'UNKNOWN' and refused.output.startswith('Not run:') and not refused.ran, command


def test_macro_values_stay_one_argument_and_secrets_are_masked(plugins, tmp_path):
    folder, make = plugins
    marker = tmp_path / 'marker'
    program = make('check_args', 'import sys,os; print(len(sys.argv)-1, "~".join(sys.argv[1:]), "ROBIN" in os.environ)')
    os.environ['ROBIN'] = 'secret-from-parent'
    try:
        runner = PluginRunner(enabled=True, folders=[str(folder)])
        outcome = runner.run(program + ' -H $HOSTADDRESS$ -p $USER2$ $ARG1$',
                             {'HOSTADDRESS': 'a b; $(touch %s) `x` > y' % marker, 'USER2': 'hunter2pw', 'ARG1': '-w 1'},
                             secrets=['hunter2pw'])
    finally:
        del os.environ['ROBIN']
    assert outcome.ran and not marker.exists()
    # Six arguments whatever the address holds; the parent's environment is not passed on.
    assert outcome.output.startswith('6 -H~a b; $(touch') and outcome.output.endswith('-p~***~-w~1 False'), outcome.output
    assert 'hunter2pw' not in outcome.output and 'hunter2pw' not in ' '.join(outcome.argv)
    assert outcome.argv[1:3] == ('-H', 'a b; $(touch %s) `x` > y' % marker)


def test_macros_inside_arguments_expand_without_adding_arguments():
    from pgadmin.cdeadmin.health_reporter.runner import arguments
    macros = {'HOSTADDRESS': 'a b -x', 'ARG1': '-H $HOSTADDRESS$ -w 1', 'ARG2': '$HOSTADDRESS$:80'}
    assert arguments('/p $ARG1$ -u http://$ARG2$/', macros) == ['/p', '-H', 'a b -x', '-w', '1', '-u', 'http://a b -x:80/']


def test_runner_exit_codes_perfdata_timeout_and_output_cap(plugins):
    folder, make = plugins
    runner = PluginRunner(enabled=True, folders=[str(folder)])
    outcome = runner.run(make('w', 'import sys; print("DISK low | /=91%;80;90;0;100"); print("more | \'in use\'=2.5GB"); sys.exit(1)'), {})
    assert (outcome.state, outcome.output, outcome.long_output) == ('WARNING', 'DISK low', 'more')
    assert outcome.perf == [{'label': '/', 'value': 91.0, 'unit': '%', 'warn': '80', 'crit': '90', 'min': '0', 'max': '100'},
                            {'label': 'in use', 'value': 2.5, 'unit': 'GB'}]
    assert runner.run(make('odd', 'import sys; sys.exit(9)'), {}).state == 'UNKNOWN'
    started = time.monotonic()
    slow = runner.run(make('slow', 'import subprocess,time; subprocess.Popen(["sleep","30"]); time.sleep(30)'), {}, timeout=0.5)
    assert slow.state == 'CRITICAL' and 'timed out' in slow.output and time.monotonic() - started < 10
    assert len(runner.run(make('big', 'print("x"*1000000)'), {}).output) <= 8192
    assert parse_output('')[0] == ''


class Runner:
    """Answers per host address from a table; records what was asked."""
    enabled = True

    def __init__(self):
        self.answers, self.asked = {}, []

    def run(self, command_line, macros, *, timeout, secrets):
        self.asked.append((macros['HOSTNAME'], macros.get('SERVICEDESC'), macros.get('_HOSTNOTE')))
        key = (macros['HOSTNAME'], macros.get('SERVICEDESC'))
        return Outcome(self.answers.get(key, 'OK'), 'said %s' % self.answers.get(key, 'OK'), ran=True, argv=('p',),
                       perf=[{'label': 'load', 'value': 2.0, 'unit': ''}])


class Clock:
    def __init__(self):
        self.now = time.mktime((2026, 12, 7, 12, 0, 0, 0, 0, -1))

    def __call__(self):
        return self.now


def cycle(engine, clock, seconds=301):
    clock.now += seconds
    engine.tick()
    engine.drain()


@pytest.fixture
def stored(tmp_path):
    store_module = pytest.importorskip('pgadmin.cdeadmin.health_reporter.store')
    store = store_module.HealthStore(tmp_path / 'health.fdb')
    try:
        store.states()
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    yield store
    store.close()


def test_scheduler_reachability_host_down_persistence_and_rollups(stored):
    definitions, config = build()
    clock, runner = Clock(), Runner()
    engine = Engine(config, stored, runner, clock=clock, resources={'USER1': '/p', 'USER2': 'pw'})
    cycle(engine, clock, 400)
    assert {k: s.state for k, s in engine.states.items()} == {'host:gate': 'UP', 'host:web': 'UP', 'service:gate/disk': 'OK',
                                                            'service:web/disk': 'OK'}
    runner.answers = {('gate', None): 'CRITICAL', ('web', None): 'CRITICAL', ('web', 'disk'): 'CRITICAL'}
    for _ in range(4):
        cycle(engine, clock)
    assert engine.states['host:gate'].state == 'DOWN' and engine.states['host:gate'].state_type == 'HARD'
    assert engine.states['host:web'].state == 'UNREACHABLE'
    # A service failing on a host that is down is hard at once, without counting attempts.
    assert engine.states['service:web/disk'].state_type == 'HARD'
    engine.close()

    again = Engine(config, stored, runner, clock=clock)
    assert again.states['host:web'].state == 'UNREACHABLE'
    again.close()
    assert stored.results('host:gate') and stored.events('host:gate') and stored.run_log('host:gate')[0]['command_name'] == 'check_it'
    hours = stored.rollups('host:gate', 'hour')
    assert any(r['metric'] == 'perf:load' and r['n_count'] >= 2 and r['low_value'] == 2.0 for r in hours)
    stored.prune(clock.now + 20 * 86400)
    assert not stored.results('host:gate') and stored.rollups('host:gate', 'day')
    stored.prune(clock.now + 800 * 86400)
    assert not stored.rollups('host:gate', 'day') and not stored.events('host:gate')


def test_nothing_runs_while_commands_are_off(stored):
    _, config = build()
    clock, runner = Clock(), Runner()
    runner.enabled = False
    engine = Engine(config, stored, runner, clock=clock)
    cycle(engine, clock, 4000)
    assert not runner.asked and all(s.state is None and s.note == 'command execution is off' for s in engine.states.values())
    engine.close()


def test_dependency_holds_back_and_keeps_the_last_state(stored):
    _, config = build(OBJECTS + '''
define servicedependency {
    host_name                      gate
    service_description            disk
    dependent_host_name            web
    dependent_service_description  disk
    execution_failure_criteria     c
}
''')
    clock, runner = Clock(), Runner()
    engine = Engine(config, stored, runner, clock=clock, resources={'USER2': 'pw'})
    cycle(engine, clock, 400)
    runner.answers = {('gate', 'disk'): 'CRITICAL'}
    cycle(engine, clock)
    runner.asked.clear()
    cycle(engine, clock)
    assert ('web', 'disk') not in [(a, b) for a, b, _ in runner.asked]
    held = engine.states['service:web/disk']
    assert held.state == 'OK' and held.note.startswith('held back')
    engine.close()


def test_import_export_round_trip(stored, tmp_path):
    source = tmp_path / 'source'
    (source / 'objects').mkdir(parents=True)
    (source / 'objects' / 'all.cfg').write_text(OBJECTS)
    (source / 'resource.cfg').write_text('$USER1$=/opt/plugins\n$USER2$=very-secret-value\n')
    (source / 'nagios.cfg').write_text('cfg_dir=objects\nresource_file=resource.cfg\ninterval_length=30\nuse_syslog=1\n')
    findings, counts = commands.read_configuration(str(source / 'nagios.cfg'), stored, 'tester', 1.0)
    assert counts['checks'] == 4 and not [f for f in findings if f.severity == 'error'], findings
    assert commands.configuration(stored).checks['host:web'].interval == 150
    assert commands.configuration(stored).commands['check_it'][1].endswith('imported by tester')

    definitions, main = stored.configuration()
    files = export.export_files(definitions, main)
    assert 'very-secret-value' not in ''.join(files.values())
    assert 'interval_length=30' in files['nagios.cfg'] and 'use_syslog=1' in files['nagios.cfg']
    target = tmp_path / 'target'
    target.mkdir()
    for name, text in files.items():
        (target / name).write_text(text)
    reread = nagios_parse.load_configuration(
        str(target / 'nagios.cfg'), lambda p: Path(p).read_text(), lambda p: [(e.path, e.is_dir()) for e in os.scandir(p)])
    assert not reread.findings, reread.findings

    def shape(items):
        return sorted((d.type, sorted(d.attrs.items())) for d in items)
    assert shape(reread.definitions) == shape(definitions)
    assert commands.resources(str(source / 'resource.cfg'))['USER2'] == 'very-secret-value'


def test_command_line_import_run_status_export(stored, plugins, tmp_path, monkeypatch):
    from flask import Flask
    folder, make = plugins
    make('check_it', 'print("PING OK | rta=1ms")')
    source = tmp_path / 'cli'
    source.mkdir()
    (source / 'hosts.cfg').write_text('define command {\n command_name c\n command_line $USER1$/check_it\n}\n'
                                      'define host {\n host_name one\n check_command c\n max_check_attempts 1\n}\n')
    (source / 'resource.cfg').write_text('$USER1$=%s\n' % folder)
    (source / 'nagios.cfg').write_text('cfg_file=hosts.cfg\n')
    stored.close()
    monkeypatch.setenv('CDEADMIN_HEALTH_STORE_PATH', str(tmp_path / 'health.fdb'))
    app = Flask(__name__)
    commands.init_app(app)
    cli = app.test_cli_runner()

    def run(*args):
        result = cli.invoke(args=list(args))
        assert result.exit_code == 0, (result.output, result.exception)
        return result.output
    assert '1 checks' in run('cde-health-import', str(source / 'nagios.cfg'))
    # Off by default: the run says so and nothing is executed.
    assert 'Command execution is off' in run('cde-health-run', '--seconds', '1', '--resource-file', str(source / 'resource.cfg'))
    assert 'not yet checked' in run('cde-health-status')
    app.config.update(CDEADMIN_HEALTH_COMMANDS_ENABLED=True, CDEADMIN_HEALTH_PLUGIN_FOLDERS=[str(folder)])
    run('cde-health-run', '--seconds', '2', '--resource-file', str(source / 'resource.cfg'))
    assert 'host:one\tUP (HARD 1)\tPING OK' in run('cde-health-status')
    assert 'host.cfg' in run('cde-health-export', str(tmp_path / 'out'))
