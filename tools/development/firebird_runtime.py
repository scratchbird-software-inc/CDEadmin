#!/usr/bin/env python3
"""Install the reference Firebird 5.0.4 runtime for embedded attachments and tests.

The embedded provider and the Firebird pytest files need a complete Firebird 5
runtime (client library, Engine13 and the other plugins, message file, ICU and
time-zone data), not a client library alone. This tool extracts that runtime from
the official ``firebirdsql/firebird:5.0.4`` image into ``.devstate/firebird-runtime/5.0.4``
(ignored by Git), checks it against the pinned client-library hash, proves it by
creating and dropping an embedded database, and prints the environment to export.

    python tools/development/firebird_runtime.py            # install if missing, verify
    python tools/development/firebird_runtime.py --env      # print export lines only
    python tools/development/firebird_runtime.py --force    # reinstall

Linux x86-64 only: the image is Linux. Windows and macOS need the vendor
distribution of the same version; select it with the same three variables.
Nothing is installed system-wide and the image's own server is never started.
The image's generated ``SYSDBA.password`` and logs are not copied.
"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
VERSION = '5.0.4'
IMAGE = f'firebirdsql/firebird:{VERSION}'
TARGET = ROOT / '.devstate' / 'firebird-runtime' / VERSION
CLIENT = 'lib/libfbclient.so.5.0.4'
CLIENT_SHA256 = '19f820868a7524faafc7e334c745a86edabe48f18a35e77b27667778c65b504c'
OMIT = ('SYSDBA.password', 'firebird.log', 'replication.log')


def environment(runtime=TARGET):
    runtime = Path(runtime)
    library = os.environ.get('LD_LIBRARY_PATH')
    return {'FIREBIRD': str(runtime),
            'LD_LIBRARY_PATH': str(runtime / 'lib') + (':' + library if library else ''),
            'CDEADMIN_FIREBIRD_CLIENT_LIBRARY': str(runtime / CLIENT)}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def installed(runtime=TARGET):
    client = Path(runtime) / CLIENT
    return client.is_file() and sha256(client) == CLIENT_SHA256 and \
        (Path(runtime) / 'plugins' / 'libEngine13.so').is_file()


def run(command, **options):
    return subprocess.run(command, check=True, capture_output=True, text=True, **options)


def install(runtime=TARGET):
    if not sys.platform.startswith('linux'):
        raise SystemExit('The reference image is Linux; install the vendor Firebird '
                         f'{VERSION} distribution and set FIREBIRD, the library path '
                         'and CDEADMIN_FIREBIRD_CLIENT_LIBRARY yourself.')
    if shutil.which('docker') is None:
        raise SystemExit('docker is needed once, to extract the runtime from ' + IMAGE)
    runtime = Path(runtime)
    runtime.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='firebird-runtime-', dir=runtime.parent))
    container = None
    try:
        try:
            container = run(['docker', 'create', IMAGE]).stdout.strip()
        except subprocess.CalledProcessError:
            run(['docker', 'pull', IMAGE])
            container = run(['docker', 'create', IMAGE]).stdout.strip()
        run(['docker', 'cp', f'{container}:/opt/firebird', str(staging / 'runtime')])
        extracted = staging / 'runtime'
        for name in OMIT:
            (extracted / name).unlink(missing_ok=True)
        if sha256(extracted / CLIENT) != CLIENT_SHA256:
            raise SystemExit(f'{IMAGE} does not carry the pinned client library; '
                             'review the new build and update CLIENT_SHA256.')
        if runtime.exists():
            shutil.rmtree(runtime)
        extracted.rename(runtime)
    finally:
        if container:
            subprocess.run(['docker', 'rm', container], capture_output=True)
        shutil.rmtree(staging, ignore_errors=True)


def verify(runtime=TARGET):
    """Create, query and drop an embedded database in a fresh process."""
    program = (
        "import sys, tempfile, pathlib\n"
        "sys.path.insert(0, %r)\n"
        "import config  # noqa\n"
        "from pgadmin.cdeadmin.user_config_db.service import _load_firebird_driver\n"
        "with tempfile.TemporaryDirectory() as d:\n"
        "    d = pathlib.Path(d)\n"
        "    driver = _load_firebird_driver(d / 'locks')\n"
        "    db = driver.create_database(str(d / 'probe.fdb'), user='SYSDBA', charset='UTF8')\n"
        "    cur = db.cursor()\n"
        "    cur.execute(\"SELECT RDB$GET_CONTEXT('SYSTEM','ENGINE_VERSION') FROM RDB$DATABASE\")\n"
        "    print(cur.fetchone()[0])\n"
        "    db.drop_database()\n" % str(ROOT / 'web'))
    python = ROOT / '.venv' / 'bin' / 'python'
    result = subprocess.run([str(python if python.exists() else sys.executable), '-c', program],
                            env=dict(os.environ, **environment(runtime)), cwd=ROOT / 'web',
                            capture_output=True, text=True)
    version = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ''
    if result.returncode or version != VERSION:
        raise SystemExit('Embedded check failed:\n' + (result.stderr or result.stdout)[-1500:])
    return version


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--env', action='store_true', help='print export lines and exit')
    parser.add_argument('--force', action='store_true', help='reinstall even if present')
    parser.add_argument('--no-verify', action='store_true')
    options = parser.parse_args(arguments)
    if options.force or not installed():
        install()
    if not installed():
        raise SystemExit('The installed runtime is incomplete.')
    if options.env:
        for name, value in environment().items():
            print(f'export {name}={value}')
        return 0
    if not options.no_verify:
        print(f'Embedded Firebird {verify()} verified in {TARGET}')
    print('Use it with:  eval "$(python tools/development/firebird_runtime.py --env)"')
    return 0


if __name__ == '__main__':
    sys.exit(main())
