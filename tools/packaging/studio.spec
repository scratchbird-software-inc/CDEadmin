# The stand-alone program (PyInstaller, one folder). build_linux.sh runs this; docs/en_US/native_packaging_and_driver_packs.rst is the specification.
import os
import subprocess
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parents[1]
WEB = ROOT / 'web'
SQLITE = ROOT / 'tools/reference_engine_demos/runtime/sqlite-tracked/3.53.0'
TOP = ['pgAdmin4', 'CDEadmin', 'config', 'config_overrides', 'branding', 'version', 'platform_helpers', 'sqlite_startup', 'sqlite_native_component', 'json_log']

# Only files that Git knows go in, so nothing that lies about on the computer that builds does; and the screen code, which is made by the build.
known = subprocess.run(['git', 'ls-files', '-z', 'web/pgadmin', 'web/migrations'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split('\0')
made = [str(p.relative_to(ROOT)) for p in (WEB / 'pgadmin/static/js/generated').rglob('*') if p.is_file()] + [str(p.relative_to(ROOT)) for p in (WEB / 'pgadmin/cdeadmin/ddn_render/native').glob('*.so')]
PARSER = WEB / 'pgadmin/cdeadmin/providers/postgresql/native'
if not list(PARSER.glob('*.so')):
    raise SystemExit('The library that reads PostgreSQL\'s SQL is missing: python tools/development/postgresql_parser.py FOLDER')
made += [str(p.relative_to(ROOT)) for p in PARSER.glob('*.so')]
made += [str(p.relative_to(ROOT)) for p in (WEB / 'pgadmin/translations').rglob('*.mo')]
LEFT_OUT = ('.mjs', '.map', '.po', '.pot', '.go', '.jsx', '.spec.js', '.ts', '.tsx')


def wanted(name):
    parts = name.split('/')
    return name and 'tests' not in parts and not name.endswith(LEFT_OUT) and 'go_helper' not in parts and not name.startswith('web/pgadmin/static/vendor/ddn/') and (ROOT / name).is_file()


files = [n for n in known + made if wanted(n)]
modules = sorted({n[len('web/'):-len('.py')].replace('/', '.').removesuffix('.__init__') for n in files if n.endswith('.py') and n.startswith('web/pgadmin/')})
datas = [(str(ROOT / n), str(Path(n).relative_to('web').parent)) for n in files if not n.endswith('.py') or n.startswith('web/migrations/')]
datas += [(str(ROOT / 'tools/packaging/studio_settings.py'), '.'), (str(ROOT / 'LICENSE'), 'licences'), (str(ROOT / 'NOTICE'), 'licences'), (str(PARSER / 'LICENSES.txt'), 'licences/libpg_query')]
helpers = [(str(p), 'sqlite') for p in SQLITE.glob('helpers/*/*.so')]
datas += [(str(p), 'sqlite') for p in SQLITE.glob('helpers/*/*.so.json')]      # Studio checks each helper against the record beside it, so both go in unchanged
datas += [(str(p), 'pgadmin/cdeadmin/native') for p in Path(os.environ.get('SBSTUDIO_SQLITE_CONFIG', ROOT / '.venv/lib')).glob('_cdeadmin_dbconfig*')]      # sqlite_native_component.py checks it against its .json, so it goes in unchanged

# The clients of other databases come later as driver packs. mysql is also under the GPL: condition 17 of docs/RELEASE_GATE.md says what replaces it. Studio says which one is missing when a person picks such a database.
LATER = ['mariadb', 'mysql', '_mysql_connector', 'pyarrow', 'pandas', 'numpy', 'duckdb', '_duckdb', 'googleapiclient', 'google_auth_oauthlib', 'boto3', 'botocore', 'azure', 'msal', 'grpc', 'pymilvus', 'neo4j', 'cassandra', 'pymongo', 'bson',
         'redis', 'hiredis', 'pyignite', 'clickhouse_connect', 'influxdb_client_3', 'opensearchpy', 'selenium', 'pytest', 'pip', 'setuptools', 'tkinter', 'IPython', 'matplotlib', 'config_local', 'config_distro']
# One person on one computer signs in to nothing, so what signs people in at a server stays out; a database in the cloud is not deployed from here (studio_settings.py), and pages are not compressed on the way to the same computer.
LATER += ['ldap3', 'pyasn1', 'gssapi', 'authlib', 'joserfc', 'requests', 'requests_oauthlib', 'oauthlib', 'charset_normalizer', 'flask_compress', 'brotli', 'pyotp', 'qrcode', 'typer', 'rich', 'pgacloud', 'google.auth', 'google.oauth2', 'google.api_core', 'google.api', 'google.rpc', 'google.type', 'google.cloud', 'google.longrunning', 'google.logging', 'google.gapic']

# Other packages can use these and do without them: tools for tests, other ways to wait, a coloured traceback, a C reader that only building needs.
LATER += ['_pytest', 'pluggy', 'iniconfig', 'pygments', 'trio', 'outcome', 'sniffio', 'sortedcontainers', 'attr', 'attrs', 'dotenv', 'websocket', 'pycparser']

a = Analysis([str(ROOT / 'tools/packaging/studio_main.py')], pathex=[str(WEB)], binaries=helpers, datas=datas,
             hiddenimports=TOP + modules + collect_submodules('passlib.handlers') + ['engineio.async_drivers.threading', 'sqlalchemy_firebird', 'sqlalchemy.dialects.sqlite', 'logging.config', 'firebird.driver', 'psycopg_c', 'psycopg_c._psycopg', 'psycopg_c.pq'],
             excludes=LATER, module_collection_mode={'pgadmin': 'py', **{name: 'py' for name in TOP}})
a.binaries = [b for b in a.binaries if not Path(b[0]).name.startswith('libfbclient')]     # the system's own, if it has one; ours is in the folder firebird
# Every package by others that goes in stands in packages.json with its licence and its reason, and its licence text goes along. A new one stops the build.
import sys
sys.path.insert(0, str(ROOT / 'tools/packaging'))
import packages
a.datas += packages.licences(packages.inside([name for name, _file, _kind in a.pure] + [name for name, _file, kind in a.binaries if kind == 'EXTENSION']))
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='studio', console=True, strip=True, upx=False)
COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='studio')
