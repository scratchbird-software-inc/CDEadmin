#!/usr/bin/env python3
"""One command to bring the demonstration estate up for testing, and to take it down again.

    demo.sh up [--mode electron|web] [--engines core|all|NAME,NAME] [--no-seed] [--no-register] [--master-password]
    demo.sh down [--engines] [--all]       stop the application; with --engines also the engines this tool started
    demo.sh restart                         stop and start the application only (engines stay up)
    demo.sh status                          the application and every engine
    demo.sh logs [-f]                       the application log
    demo.sh engines start|stop|status [core|all|NAME,NAME]

The application runs in desktop mode (no login) on a state directory of its own, ``.devstate/demo``, which is
ignored by git and never touches a real configuration. Engine lifecycle, seeding and profile registration are
the existing ``reference_engine_demos`` tools; this adds the part that runs the application and ties the steps
together. Demonstration passwords are in ``tools/reference_engine_demos/README.md`` (for example
``CDEadminDemo-2026!``); engines that need one prompt on first connection.
"""
import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / 'tools/reference_engine_demos'
STATE = ROOT / '.devstate/demo'
APPLICATION = STATE / 'application'
PID_FILE = STATE / 'app.json'
LOG_FILE = STATE / 'app.log'
ENGINES_FILE = STATE / 'engines.json'
VENV_PYTHON = ROOT / '.venv/bin/python3'
PYTHON = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable

GROUPS = {
    'core': ['sqlite', 'duckdb', 'firebird', 'postgresql', 'mysql', 'mariadb'],
    'files': ['sqlite', 'duckdb'],
}
PORT = 5051
DEMO_SECRET = 'CDEadminDemo-2026!'  # the demo vault's password and database key (a disposable fixture, same as the engines')
KEY = 'cdeadmin-demo'  # the web mode's access key: desktop mode has no login, so this is its only gate


def say(text):
    print(text, flush=True)


def estate(*arguments, capture=False):
    command = [PYTHON, str(DEMO / 'demo_estate.py'), *arguments]
    if capture:
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    return subprocess.run(command, cwd=ROOT).returncode


def all_engines():
    return estate('list', capture=True).stdout.split()


def resolve(selection):
    names = all_engines()
    if selection in (None, '', 'core'):
        return GROUPS['core']
    if selection == 'all':
        return names
    if selection in GROUPS:
        return GROUPS[selection]
    chosen = [part.strip() for part in selection.split(',') if part.strip()]
    unknown = [name for name in chosen if name not in names]
    if unknown:
        raise SystemExit(f'Unknown engine(s): {", ".join(unknown)}. Known: {", ".join(names)}')
    return chosen


def engine_states():
    result = estate('status', capture=True)
    try:
        return {row['engine']: row for row in json.loads(result.stdout)}
    except (ValueError, KeyError):
        return {}


def remembered():
    try:
        return json.loads(ENGINES_FILE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []


def remember(names):
    STATE.mkdir(parents=True, exist_ok=True)
    ENGINES_FILE.write_text(json.dumps(sorted(set(remembered()) | set(names))), encoding='utf-8')


def start_engines(names, seed):
    failures = []
    for name in names:
        before = engine_states().get(name, {})
        say(f'== {name}: start')
        if estate('start', name) != 0:
            failures.append(name)
            continue
        if before.get('runtime') != 'file':
            remember([name])
        if seed and not engine_states().get(name, {}).get('seeded'):
            say(f'== {name}: seed')
            if estate('seed', name) != 0:
                failures.append(name + ' (seed)')
    return failures


def stop_engines(names):
    for name in names:
        say(f'== {name}: stop')
        estate('stop', name)


# --- the application -----------------------------------------------------------------------------------------

def vault_path():
    """The user-configuration vault in use: the demo's own unless --vault chose another (kept in vault.txt)."""
    try:
        chosen = (STATE / 'vault.txt').read_text(encoding='utf-8').strip()
    except OSError:
        chosen = ''
    return chosen or str(APPLICATION / 'user_configuration.fdb')


def choose_vault(path):
    """Use an existing vault. A copy is taken first, once per file, because the application writes to it."""
    import shutil
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise SystemExit(f'No such vault file: {source}')
    STATE.mkdir(parents=True, exist_ok=True)
    copy = STATE / f'vault-backup-{source.name}.{time.strftime("%Y%m%dT%H%M%S")}'
    if not list(STATE.glob(f'vault-backup-{source.name}.*')):
        shutil.copy2(source, copy)
        say(f'Backed up {source} to {copy}')
    (STATE / 'vault.txt').write_text(str(source), encoding='utf-8')


def desktop_user():
    """The desktop user the demo configuration database holds (a vault sign-in renames it); a new one is cdeadmin@localhost."""
    import sqlite3
    try:
        with sqlite3.connect(f'file:{APPLICATION / "cdeadmin.db"}?mode=ro', uri=True) as database:
            row = database.execute('SELECT email FROM user ORDER BY id LIMIT 1').fetchone()
        if row and row[0]:
            return row[0]
    except sqlite3.Error:
        pass
    return 'cdeadmin@localhost'


def settings(master_password):
    folder = str(APPLICATION)
    return {'SERVER_MODE': False, 'DEBUG': False, 'TESTING': False, 'DATA_DIR': folder,
            'SQLITE_PATH': f'{folder}/cdeadmin.db', 'CONFIG_DATABASE_URI': '',
            'CDEADMIN_OPERATION_STORE_PATH': f'{folder}/operations.json',
            'CDEADMIN_DESIGN_STORE_PATH': f'{folder}/designs.db',
            'LOG_FILE': f'{folder}/cdeadmin.log', 'SESSION_DB_PATH': f'{folder}/sessions',
            'STORAGE_DIR': f'{folder}/storage', 'AZURE_CREDENTIAL_CACHE_DIR': f'{folder}/azure',
            'KERBEROS_CCACHE_DIR': f'{folder}/kerberos', 'MASTER_PASSWORD_REQUIRED': bool(master_password),
            'USER_CONFIGURATION_DATABASE_PATH': vault_path(), 'USER_CONFIGURATION_DATABASE_DSN': None,
            'ALLOW_SAVE_PASSWORD': True, 'USER_CONFIG_LOGIN_REQUIRED': False,
            'DESKTOP_USER': desktop_user(), 'DEFAULT_SERVER': '127.0.0.1', 'DEFAULT_SERVER_PORT': PORT}


def write_launcher(master_password):
    """A script that runs one of the application's own entry points on the demo state directory."""
    STATE.mkdir(parents=True, exist_ok=True)
    APPLICATION.mkdir(parents=True, exist_ok=True)
    launcher = STATE / 'launch.py'
    launcher.write_text(
        'import os, runpy, sys\n'
        f'sys.path.insert(0, {str(ROOT / "web")!r})\n'
        'import config\n'
        f'for name, value in {settings(master_password)!r}.items():\n    setattr(config, name, value)\n'
        'target = os.environ.get("CDEADMIN_DEMO_ENTRY", "CDEadmin.py")\n'
        'if target == "register":\n'
        f'    sys.argv = ["register_demo_profiles.py", "--user", config.DESKTOP_USER]\n'
        f'    runpy.run_path({str(DEMO / "register_demo_profiles.py")!r}, run_name="__main__")\n'
        'elif target == "init":\n'
        '    # The application creates its configuration database when it first starts; do that without serving.\n'
        '    os.environ["PGADMIN_SERVER_MODE"] = "OFF"\n'
        '    import builtins\n'
        '    builtins.SERVER_MODE = False\n'
        '    from pgadmin import create_app\n'
        '    create_app()\n'
        'else:\n'
        f'    runpy.run_path({str(ROOT / "web/CDEadmin.py")!r}, run_name="__main__")\n',
        encoding='utf-8')
    return launcher


def environment(launcher):
    """The application environment: the demo clients' variables (what environment.sh sets) plus the launcher."""
    env = dict(os.environ, CDEADMIN_DESKTOP_PYTHON=PYTHON, CDEADMIN_DESKTOP_LAUNCHER=str(launcher),
               CDEADMIN_DESKTOP_DATA_DIR=str(STATE / 'electron-profile'), PGADMIN_SERVER_MODE='OFF')
    return env


def run_entry(launcher, entry):
    env = dict(environment(launcher), CDEADMIN_DEMO_ENTRY=entry)
    return subprocess.run([PYTHON, str(launcher)], cwd=ROOT / 'web', env=env).returncode


def running():
    try:
        record = json.loads(PID_FILE.read_text(encoding='utf-8'))
        os.kill(record['pid'], 0)
        return record
    except (OSError, ValueError, KeyError):
        return None


def free_port():
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def start_application(mode, master_password, register):
    record = running()
    if record:
        say(f'The application is already running ({record["mode"]}, pid {record["pid"]}). Use restart or down.')
        return 0
    launcher = write_launcher(master_password)
    if not (APPLICATION / 'cdeadmin.db').exists():
        say('== creating the demo configuration database')
        if run_entry(launcher, 'init') != 0:
            say('Could not create the configuration database (see the output above).')
            return 1
    if register:
        say('== registering the demonstration connection profiles (idempotent; backs up the configuration first)')
        if run_entry(launcher, 'register') != 0:
            say('Profile registration failed (see the output above); starting the application anyway.')
    env = environment(launcher)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log = LOG_FILE.open('ab')
    if mode == 'electron':
        if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            say('No display is available (DISPLAY and WAYLAND_DISPLAY are unset); use --mode web or run from a desktop session.')
            return 1
        command = ['node', str(ROOT / 'runtime/node_modules/electron/cli.js'), '.']
        process = subprocess.Popen(command, cwd=ROOT / 'runtime', env=env, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        address = 'the Electron window'
    else:
        env.update(PGADMIN_INT_PORT=str(PORT), PGADMIN_INT_KEY=KEY, PGADMIN_SERVER_MODE='OFF')
        process = subprocess.Popen([PYTHON, '-s', str(launcher)], cwd=ROOT / 'web', env=dict(env, CDEADMIN_DEMO_ENTRY='CDEadmin.py'),
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        address = f'http://127.0.0.1:{PORT}/?key={KEY}'
    PID_FILE.write_text(json.dumps({'pid': process.pid, 'mode': mode, 'started': time.time()}), encoding='utf-8')
    begun = time.monotonic()
    deadline = begun + 180
    while time.monotonic() < deadline:
        if process.poll() is not None:
            say(f'The application exited early (code {process.returncode}); see {LOG_FILE}')
            PID_FILE.unlink(missing_ok=True)
            return 1
        if mode == 'web':
            try:
                urllib.request.urlopen(f'http://127.0.0.1:{PORT}/misc/ping?key={KEY}', timeout=2).read()
                break
            except OSError:
                time.sleep(1)
                continue
        if time.monotonic() - begun > 8:
            break
        time.sleep(1)
    if mode == 'web':
        unlock_demo_vault()
    say(f'The application is running ({mode}, pid {process.pid}): {address}. Log: {LOG_FILE}')
    return 0


def unlock_demo_vault():
    """Unlock the demo vault through the application's own desktop-unlock route (the Electron splash does the same), so
    the Data viewer and SQL editor, which need the vault, work in the browser. Only the demo's own vault is unlocked."""
    if vault_path() != str(APPLICATION / 'user_configuration.fdb'):
        say('A chosen vault is in use: sign in to it yourself; it was not unlocked.')
        return
    body = json.dumps({'username': desktop_user(), 'password': DEMO_SECRET, 'database_key': DEMO_SECRET}).encode()
    request = urllib.request.Request(f'http://127.0.0.1:{PORT}/authenticate/desktop_unlock?key={KEY}', data=body,
                                     headers={'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(request, timeout=60).read()
        say('The demo vault is unlocked.')
    except OSError as error:
        say(f'Could not unlock the demo vault ({error}); the Data viewer will refuse until it is unlocked.')


def stop_application():
    record = running()
    if not record:
        PID_FILE.unlink(missing_ok=True)
        say('The application is not running.')
        return
    group = os.getpgid(record['pid'])
    os.killpg(group, signal.SIGTERM)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        try:
            os.killpg(group, 0)
        except OSError:
            break
        time.sleep(.5)
    else:
        os.killpg(group, signal.SIGKILL)
    PID_FILE.unlink(missing_ok=True)
    say('The application is stopped.')


def status():
    record = running()
    say(f'application: {"running (" + record["mode"] + ", pid " + str(record["pid"]) + ")" if record else "stopped"}')
    say(f'state directory: {STATE}')
    for name, row in engine_states().items():
        say(f'  {name:20} {row.get("runtime", "?"):9} {"seeded" if row.get("seeded") else "not seeded"}')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='action', required=True)
    up = commands.add_parser('up', help='start engines, seed, register profiles, run the application')
    up.add_argument('--mode', choices=('electron', 'web'), default='electron')
    up.add_argument('--engines', default='core', help='core (default), files, all, or NAME,NAME')
    up.add_argument('--no-seed', action='store_true')
    up.add_argument('--no-register', action='store_true')
    up.add_argument('--vault', help='use this existing user_configuration.fdb instead of a new demo vault (a backup copy is taken first)')
    up.add_argument('--master-password', action='store_true', help='require a master password, as a real install does')
    down = commands.add_parser('down', help='stop the application (and engines)')
    down.add_argument('--engines', action='store_true', help='also stop the engines this tool started')
    down.add_argument('--all', action='store_true', help='also stop every demonstration engine')
    restart = commands.add_parser('restart', help='restart the application only')
    restart.add_argument('--mode', choices=('electron', 'web'))
    restart.add_argument('--vault', help='use this existing user_configuration.fdb (see up --vault); "demo" returns to the demo vault')
    commands.add_parser('status')
    logs = commands.add_parser('logs')
    logs.add_argument('-f', action='store_true')
    engines = commands.add_parser('engines', help='start, stop or show engines only')
    engines.add_argument('verb', choices=('start', 'stop', 'status'))
    engines.add_argument('selection', nargs='?', default='core')
    engines.add_argument('--no-seed', action='store_true')
    args = parser.parse_args()
    if args.action in ('up', 'restart') and getattr(args, 'vault', None):
        if args.vault == 'demo':
            (STATE / 'vault.txt').unlink(missing_ok=True)
        else:
            choose_vault(args.vault)
    if args.action == 'up':
        failures = start_engines(resolve(args.engines), not args.no_seed)
        if failures:
            say('These engines did not come up: ' + ', '.join(failures) + ' (the rest are running)')
        return start_application(args.mode, args.master_password, not args.no_register) or (1 if failures else 0)
    if args.action == 'down':
        stop_application()
        if args.all:
            stop_engines(all_engines())
        elif args.engines:
            stop_engines(remembered())
            ENGINES_FILE.unlink(missing_ok=True)
        return 0
    if args.action == 'restart':
        record = running()
        mode = args.mode or (record or {}).get('mode', 'electron')
        stop_application()
        return start_application(mode, False, False)
    if args.action == 'status':
        status()
        return 0
    if args.action == 'logs':
        os.execvp('tail', ['tail', *(['-f'] if args.f else ['-n', '200']), str(LOG_FILE)])
    if args.verb == 'status':
        status()
    elif args.verb == 'start':
        failures = start_engines(resolve(args.selection), not args.no_seed)
        return 1 if failures else 0
    else:
        stop_engines(resolve(args.selection))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
