# Native Windows and macOS development

This is the host-OS path for Windows and macOS. For the Linux reference estate
(including WSL2 and VM guests), use [README.md](README.md) and
`bash tools/development/dev.sh` instead.

This workflow runs the application, Python extensions and native engine clients
on the host OS. It does not use WSL, Linux client libraries, or Docker. Network
database servers may be local native installations or explicit remote test
servers. A successful environment job is not qualification of unconfigured
network engines, ScratchBird monitoring history, or every administrative tool.

The GitHub workflow **Native development environments** qualifies Windows x64,
Intel macOS and Apple Silicon macOS separately. The tested runner targets
are Windows Server 2025 x64 and macOS 15 on both architectures; other OS
versions are not covered by this matrix. Use its failure inventory and
native provider receipts; a Linux pass does not establish platform support.

## Prerequisites

Use a local writable checkout, standard CPython 3.14, Node 22.22.x, Corepack,
Git and CMake. Keep the repository's Yarn pin and lockfile. Do not copy another
machine's virtual environment, native runtime, node_modules or configuration DB.

On Windows install Visual Studio C++ Build Tools with the Windows SDK and the
[current x64 Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist).
The redistributable must be at least as recent as the toolset used by the
native clients. The runtime hook loads it before vendor DLL directories;
an older CRT bundled with one engine must not be selected for another.
Run
PowerShell with ordinary developer permissions. This bootstrap targets x64
Python and native x64 libraries; Windows ARM is not qualified by the matrix.

On macOS install Xcode command-line tools and Homebrew, then:

```bash
brew install libpq openssl@3 krb5 pkg-config cmake bison icu4c libxml2 lz4 zstd readline zlib
```

The clients stage builds an owned CPython 3.14.8 interpreter on macOS against
the required SQLite library. It does not replace Apple's Python or SQLite.
Windows loads the owned SQLite DLL before Python's `_sqlite3` extension.
The owned macOS build enables CPython's loadable SQLite extension APIs. Native
verification refuses an interpreter missing these APIs. Existing interpreter
fingerprints must be rebuilt in a fresh owned runtime when this option changes.

SQLite's query editor includes a session-local native library workflow. The
application operator provisions trusted host libraries and sets
`CDEADMIN_SQLITE_EXTENSION_MANIFEST` to an absolute JSON file, for example:

```json
{"format":"scratchrobin.sqlite.extensions@1","extensions":[
  {"id":"approved-module","path":"/absolute/host/module.so","sha256":"<64 lowercase hex characters>","entrypoint":"sqlite3_extension_init"}
]}
```

Use the platform's native library suffix. The entry point is optional; SQLite
can select its native default. Approval includes native dependencies resolved
by the application host loader. The application stages and verifies the main
library bytes privately, then loads on explicit confirmation into the retained
query session. Libraries that depend on files beside the original library need
an installation with host-resolvable dependencies; the private copy changes
that directory. Browser requests cannot submit host paths or new approvals.
Pending transaction work blocks loading. SQL `load_extension()` stays disabled.
Native initialization can have irreversible effects; a failed initialization
blocks further session use and remains an unknown outcome. Read its receipt,
then close the session. Closing ends the connection and attempts to remove its
private staging. Extensions using SQLite's permanent-load facility may retain
machine code or process-wide state. Closing does not undo external effects.
Reopening does not automatically reload. Review and loading require native
administration and filesystem permissions in addition to query execution.

The adopted source is the standalone open SBN tree in the authorized
ScratchWeaver checkout. Publication of this standalone integration is authorized. Set
`SCRATCHROBIN_DDN_SOURCE` to that checkout; the old public SBN repository is not
a fallback. Read `project/sbn/README.md` and its public utility declarations.
The intake captures and rebuilds only standalone SBN in consumer-owned work;
it never builds commercial Weaver or modifies the active source checkout.

`tools/refresh_ddn.py` reuses pinned tools from the source's `.work` when
available, or provisions exact native Node/TypeScript versions with checked
archive integrity. Set `SCRATCHROBIN_DDN_NODE` and
`SCRATCHROBIN_DDN_TYPESCRIPT` for explicitly provisioned native tools. These are
build dependencies; SBN's shipped viewer/designer run in the browser.
Windows/macOS receipts remain required from the platform stream.

CI/container acquisition requires an explicitly configured
`CDEADMIN_DDN_SOURCE_URL` with authorized source access. Unpublished source
changes must be captured locally; they cannot be fetched from an older release.
Publish only the standalone open SBN dependency; commercial Weaver remains excluded.

Updated 2026-11-03 (owner direction): SBN now comes only from the public
`ScratchBird-Notation` repository; ScratchWeaver's copy is diverging on
purpose and is no longer a source. Set `SCRATCHROBIN_DDN_SOURCE` to a
public checkout (the default is the sibling `../ScratchBird-Notation`). CI
clones that repository unless `CDEADMIN_DDN_SOURCE_URL` names another copy of
it. The public build also minifies with locked esbuild and terser packages;
the intake installs them from the public lock, integrity-checked, without
package scripts.

## Windows stages

From the CDEadmin checkout, use an evidence directory outside the repository:

```powershell
$evidence = 'C:\dev-evidence\cdeadmin-native'
$env:SCRATCHROBIN_DDN_SOURCE = 'C:\src\ScratchBird-Notation'
python tools/development/native.py doctor --evidence $evidence
python tools/development/native.py clients --evidence $evidence
python tools/development/native.py python --evidence $evidence
python tools/development/native.py servers --evidence $evidence
python tools/development/native.py frontend --evidence $evidence
python tools/development/native.py desktop --evidence $evidence
python tools/development/native.py configure --evidence $evidence
python tools/development/native.py init --evidence $evidence
python tools/development/native.py verify --evidence $evidence
python tools/development/native.py fixtures --evidence $evidence
python tools/development/native.py run --evidence $evidence
```

Select the interpreter explicitly if `python` is not CPython 3.14. The
`native.ps1` wrapper accepts `-Python`, `-Stage`, and `-Evidence`; it does not
invoke WSL or change execution policy. The older `dev.ps1` remains the WSL
wrapper for the separate Linux reference estate.

## macOS stages

```bash
export SCRATCHROBIN_PYTHON=/absolute/path/to/python3.14
export SCRATCHROBIN_DDN_SOURCE="$HOME/src/ScratchBird-Notation"
bash tools/development/native.sh doctor --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh clients --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh python --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh servers --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh frontend --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh desktop --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh configure --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh init --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh verify --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh fixtures --evidence "$HOME/dev-evidence/cdeadmin-native"
bash tools/development/native.sh run --evidence "$HOME/dev-evidence/cdeadmin-native"
```

The clients stage expands the verified, architecture-specific Firebird vendor
package into this checkout's `.native` directory. It does not execute installer
scripts, require an administrator framework installation, or register a system
Firebird service.

Open <http://127.0.0.1:5051>. `init` prompts for the initial application account;
its credentials are separate from database credentials. `configure` preserves
existing configuration. Use a fresh evidence directory for each verification
run; existing receipts and owned fixtures are not overwritten.

To launch the Electron desktop application, use `run-desktop` in place of
`run`. It uses the same native Python environment and canonical launcher,
with desktop preferences under `.devstate/desktop`. Existing `dev_config.json`
and installed application profiles are preserved. The desktop verification
launches Electron and checks that the compiled explorer workbench mounts,
using an isolated configuration database and desktop profile. Browser and
desktop checks wait until the startup overlay is removed before capturing
successful screenshots.

## What is provisioned and tested

Native downloads are pinned by URL and SHA-256 in `native_assets.py`:

- SQLite 3.53.0 with FTS3/4/5, R-tree/Geopoly, DBSTAT/DBPAGE, math/percentile,
  C array, session/preupdate facilities, column metadata and threading.
  Runtime checks observe the native modules as well as the version. A changed
  library fingerprint requires a fresh owned runtime. Enabling native C APIs
  records engine availability; it does not certify every application adapter.
  The clients stage also builds the public SQLite recovery API from the pinned
  full source archive and links it to this same owned SQLite runtime. Its
  library and adjacent provenance manifest are retained together. Native launch
  environments set `CDEADMIN_SQLITE_RECOVERY_LIBRARY` to that platform library.
- Firebird 5.0.4, including its native client and embedded engine runtime.
- MariaDB Connector/C 3.4.8 and the project's patched Connector/Python 1.1.14.
- PostgreSQL 18.3 Windows SDK and command-line tools; macOS uses native libpq.
- CPython 3.14.8 source for the macOS interpreter build.

Application, demo and regression Python requirements are resolved together,
followed by the patched MariaDB wheel and `pip check`. A source-build failure
is a failure, not permission to downgrade an engine or remove a dependency.

The native setup also installs the official ScratchBird Python wire-protocol
driver from engine revision `54b029a498393de0fb6b765996cc4f7c57211049`.
It uses host Python sockets/TLS and requires no Linux client library. This
provides the client needed by persistent monitoring history; live archive
acceptance still requires a compatible ScratchBird server and disposable
history credentials. Its source revision/tree and built-wheel hash are recorded
in `scratchbird-driver.json`. Only the SDK subtree is captured, avoiding an
unneeded full engine checkout and Windows path-length failures in other drivers.

Verification collects dependency imports, exact runtime admission, the existing
SQLite and DuckDB native provider gates, embedded Firebird editor/row/template/
profiler checks, Python contracts, JavaScript contracts, product identity and
HTTP startup through `web/CDEadmin.py`. Independent failures are retained.

The servers stage provisions MySQL 9.7.0, MariaDB 12.2.2, PostgreSQL 18.3 and
MySQL Shell 9.7.0 with their native administration tools. Windows uses verified
vendor binary archives. macOS uses verified MySQL/Shell binary archives and
builds the exact PostgreSQL/MariaDB source releases. These source builds need
additional time and disk; they do not install into system data directories.
The launcher supplies the existing `CDEADMIN_*_BINARY` settings while preserving
explicit developer overrides. Linux tools extracted by
`reference_engine_demos/bootstrap.py` are not usable on Windows or macOS.
Other providers may require additional native SDKs/tools; import checks do not
establish availability of all their external administrative executables.

The fixtures stage starts uniquely owned, loopback-only native PostgreSQL,
MySQL, MariaDB and Firebird servers, runs the existing network-driver gates,
then stops them and removes their data. It does not start/stop installed services
or use their data. Test accounts use generated secrets supplied through the
production secret-lease boundary. MySQL and MariaDB use owned TLS certificates
with certificate verification. Firebird uses a copied security database.
A cleanup failure fails qualification.
GitHub's full matrix runs these fixtures without private network credentials.
Distributed topologies and enterprise authentication require additional estates.

## Native network qualification

Use disposable test servers and accounts authorized to create/drop the gates'
owned schemas, databases and users. Create a route file outside the checkout:

```json
{
  "postgresql": {
    "route": {"host": "test-host", "port": 5432, "user": "qa", "database": "postgres"},
    "password_env": "CDEADMIN_TEST_POSTGRES_PASSWORD"
  },
  "firebird": {
    "route": {"host": "test-host", "port": 3050, "user": "SYSDBA", "charset": "UTF8"},
    "password_env": "CDEADMIN_TEST_FIREBIRD_PASSWORD",
    "database_directory": "C:\\firebird-test-data",
    "path_style": "windows"
  },
  "mysql": {
    "route": {"host": "test-host", "port": 3306, "user": "qa"},
    "password_env": "CDEADMIN_TEST_MYSQL_PASSWORD"
  },
  "mariadb": {
    "route": {"host": "test-host", "port": 3307, "user": "qa"},
    "password_env": "CDEADMIN_TEST_MARIADB_PASSWORD"
  }
}
```

Firebird's database directory belongs to the server, not the client machine.
Use `path_style: "posix"` with an absolute server-side POSIX path when needed.
Inject passwords through your environment/secret manager, not command-line
arguments, route JSON or committed configuration. Set `CDEADMIN_NATIVE_ROUTES`
to the file and run the `network` stage with a fresh external evidence directory.
Missing routes are reported as unconfigured and do not count as passed.

For GitHub network checks, set repository variable
`CDEADMIN_NATIVE_ROUTES_JSON` to the credential-free JSON and the four named
password secrets. The runners must be able to reach those test servers.
Without that configuration GitHub runs only the owned loopback network gates.
ScratchBird monitoring-history acceptance remains a separate native runtime
requirement and is not replaced with an embedded history engine.

## GitHub execution and evidence

Run the workflow from Actions, or:

```text
gh workflow run native-development.yml --ref <branch>
```

The default matrix includes all three platforms. `platforms` accepts a JSON
runner list for a targeted repair run. The workflow uses ordinary shell steps
and a repository-local evidence uploader because this repository currently
permits local actions only. It does not
relax repository/organization action permissions. Logs retain build output,
failure inventories and receipts; the job summary lists stage results.
Download each platform's evidence artifact for receipts, test XML, build logs
and browser/desktop screenshots. Private keys, owned server data and browser
profiles are excluded. Artifacts are retained for 14 days.

The `ci` stage installs host prerequisites only when `GITHUB_ACTIONS=true`;
local developers use explicit stages and review host prerequisite installation.
No native-platform completion claim should be made until the corresponding
fresh-machine job and required engine integration receipts pass.

The startup gate retains the 240,000 KiB RSS budget on Linux and Windows.
Darwin has a 256,000 KiB budget: the first Apple Silicon run measured
240,336 KiB, just above the original boundary. The explicit platform budget
keeps a bounded allowance for its native runtime footprint and is recorded
with each startup measurement.

Intel macOS has explicit wall-time budgets of 25 seconds for startup and
2.5 seconds for 5,000 contract validations. Its first hosted run measured
15.33 and 1.79 seconds respectively. A later full native run measured
20.87 seconds for cold startup; the 25-second Intel bound preserves a finite
allowance for hosted cold starts. Windows has a 35-second startup budget following hosted measurements of
18.28 and 27.62 seconds. Apple Silicon has a 12-second startup bound after
a fresh hosted start measured 9.86 seconds against the former eight-second
bound; subsequent starts also passed eight seconds. Linux retains the original
8-second limit. All platforms except Intel Mac retain the 1.5-second
contract-validation limit. Receipts record the selected
budgets; functional checks, route counts and validation work are identical.

Native schema review receipts use host process locks and atomic, flushed
publication before dispatch. Windows uses LockFileEx, write-through moves and
protected current-user-only DACLs for private files. Renderer process startup
has a separate 15-second bound; the requested renderer execution deadline
starts after the worker is ready and is still enforced. The Windows Cassandra
installation includes the official driver's documented asyncore backport.
PDF regression checks use a portable Python parser.

For fast diagnosis of native receipt locks, protected file permissions, atomic
publication and Firebird server-path contracts, `host-contracts` runs those
checks in an isolated minimal Python environment. It is an optional targeted
stage and does not count as full environment acceptance. For example:

```text
gh workflow run native-development.yml --ref <branch> -f platforms='["windows-2025"]' -f stages=host-contracts
```

POSIX reference-estate shell launcher execution is qualified on POSIX hosts.
Windows runs the separate native fixture lifecycle; it does not need Bash to
run the application or native qualification commands.

`mariadb-configure` captures the native MariaDB CMake header/function probe
inventory without building or installing the server. `desktop-probe` checks an
already provisioned Python/frontend/Electron environment and retains renderer
error messages and stacks. These optional diagnostic stages do not establish
full environment acceptance; the default nine stages remain unchanged.

SDK capture retries up to three times only for recognized transient transport
errors, preserving each attempt's log and the exact pinned revision. Authentication
or unavailable-revision failures remain failures. A partially captured clean SDK
checkout can be resumed; dirty source checkouts are preserved and rejected.
Provider workspace and dashboard-editor contract tests use a bounded five-second asynchronous
readiness allowance on hosted renderers; their functional assertions are unchanged.

Desktop qualification checks three launches with independent configuration
and desktop profiles, retaining each screenshot, console inventory and native
window/display registration. This checks the intermittent renderer errors found
in earlier Mac runs. The desktop component has a 15-minute ceiling for the
three launches; full verification allows three hours so independent Python,
JavaScript and native checks can finish their own bounded failure inventories.
The workflow's host job deadline still applies.

Qualification explicitly selects its owned SQLite configuration database and
operation store after loading configuration. An existing developer or system
configuration database URI and operation-store path cannot redirect these
startup checks into an installed profile.

`javascript-contracts` runs the complete JavaScript suite in the host Node
runtime without rebuilding Python clients or database servers. It supports
qualification of test-only changes alongside existing native environment
receipts; it does not label a partial setup as full environment acceptance.

Electron is pinned to 43.7.11, including the upstream 43.x fix for sandbox
bootstrap on documents without startup data (electron/electron#54176).
Qualification and `run-desktop` observe the actual native executable version
and reject a stale or overridden runtime. After updating the checkout, rerun
the `desktop` setup stage to install the current lockfile before launching.

`quality-contracts` runs all quality infrastructure contracts and three separate
application startup/quality measurements, retaining JUnit and each measurement
as JSON. It requires the native clients and Python stages; it does not qualify
network engines or replace the full environment acceptance matrix.


`firebird-platform` qualifies Firebird 5.0.4 network and embedded drivers, all
native conversion oracles and portable backend workflows in owned fixtures.
Windows additionally verifies XNET and Win_Sspi with a unique IPC endpoint and
isolated security mapping. Use stages
`prerequisites,doctor,clients,python,frontend,firebird-platform` for a fresh host.
It is a Firebird-specific run and does not replace full environment acceptance.
See `docs/en_US/firebird_platform_release.rst` for the four-host release reconciler,
source/artifact integrity rules and separately owned human/package/history gates.
GitHub captures the SBN revision recorded by the candidate and disables Git line
ending conversion on both checkouts so native source hashes can be reconciled.

## SQLite native file recovery

The SQLite registration and file context menus provide **Recover SQLite file**.
This opens an offline filesystem workspace and can inspect retained receipts
without attaching to the damaged database. Endpoint ownership and filesystem,
backup and restore permissions still apply. Recovering a file does not mark its
SQL runtime as verified. Registering and activating the completed copy performs
the normal native connection verification against that new file.

The recovery dependency uses `sqlite3_recover_init` and typed native values.
Replaying the shell's `.recover` SQL is not used: the qualified shell path
truncates embedded NUL text. The direct API preserves that text, native BLOBs,
64-bit keys, storage classes and applicable native schema features. Recovered
schema text is guarded against external database attachments, extension loading
and temporary-directory redirection in the isolated worker.

For a separately managed native installation, supply the complete unmodified
SQLite 3.53.0 source distribution and matching headers/library, then build in an
owned output directory:

```text
cmake -S tools/native/sqlite_recovery -B <owned-build-directory> -DCMAKE_BUILD_TYPE=Release -DSCRATCHROBIN_SQLITE_SOURCE=<sqlite-source-directory> -DSQLite3_INCLUDE_DIR=<sqlite-header-directory> -DSQLite3_LIBRARY=<sqlite-library-or-import-library>
cmake --build <owned-build-directory> --config Release
```

Use the native `.dll`, `.dylib` or `.so` and its adjacent `.json` manifest.
Windows requires the matching SQLite DLL; the C adapter keeps every handle on
the runtime linked to the recovery library. Python's verification binding must
also match the qualified SQLite source. The worker checks both identities.
Set `CDEADMIN_SQLITE_RECOVERY_LIBRARY` in the launch environment or application
configuration. Standard interpreter `bin`, `lib`, `DLLs` and the packaged
`cdeadmin/native` directory are also searched. `CDEADMIN_SQLITE_RECOVERY_ROOT`
selects private staged-image storage; `CDEADMIN_SQLITE_RECOVERY_MAX_RUNTIME_SECONDS`
sets the host's job ceiling (one day by default).

Choose a new output filename within the registration's filesystem root and
confirm that writers are stopped or isolated. The application copies the main
file and observed WAL/journal into private storage, rechecks identities and
retains their hashes. SHM is recreated privately. This is salvage, not the online
backup contract. The original is never opened by the native recovery API.
Recovery and verification run independently of the viewer, with native-step and
copy-byte observations, cancellation, deadlines and once-only durable claims.
Publication refuses an existing destination. Missing publication replies remain
unknown and can be reconciled by the expected artifact hash without replay.

Native integrity and foreign-key observations are reported separately from
application-data verification. A recovered copy may omit damaged records;
freelist recovery can include deleted records. Inspect the copy before adopting
its data. The workspace can register and activate a verified recovered file and
remove its staged images while retaining the receipt and published copy.
Windows/macOS build and workflow acceptance remain with the platform teams.

## SQLite native schema binding utility

Native client setup also builds the SQLite 3.53.0 CLI from the admitted
amalgamation and sets `CDEADMIN_SQLITE_BINARY` in the launch environment. For a
separately managed installation, set that variable (or application setting) to
the matching native `sqlite3.exe` / `sqlite3`. The application verifies its
version and exact source ID. The reviewed operation includes its executable
hash, resolved path and execution host; changes require a new review.

This utility handles FTS5 table-function dependencies during selected native
schema renames. It runs with `-safe -batch -bail`, an empty initialization file,
and an empty memory database in private temporary storage. Only schema is
provided. Its version-specific internal rename helpers never run on a user's
connection or registered file. Missing or incompatible utility availability
is reported before migration dispatch. This setup wiring is separate from
native Windows/macOS qualification by the platform teams.

## The compiled part of the diagram drawing

`tools/native/drawing_kernel/` holds the search for connector routes in C++. `tools/development/drawing_kernel.py <folder for the build files>` compiles it with
CMake and a C++17 compiler and puts one library in `web/pgadmin/cdeadmin/ddn_render/native/`, which Git ignores. The `frontend` stage runs it, and so do the
Linux, macOS, Windows and Docker package builds. It has no outside library.

* The program works without it. The same search in Python gives the same routes, more slowly, and `STUDIO_DRAWING_KERNEL=off` chooses it.
* The pip package does not hold the library, because that package is one file for every system. It uses the Python search.
* Checked on Linux x86-64 only. The steps for Windows, macOS and Docker were written on 1 January 2027 and have not been run.

## The library that reads PostgreSQL's SQL

`tools/development/postgresql_parser.py <folder for the build files>` fetches one exact version of libpg_query (BSD-3-Clause), checks its hash, adds the small interface in
`tools/native/postgresql_parser/`, compiles it with CMake and puts one library with its licences in `web/pgadmin/cdeadmin/providers/postgresql/native/`, which Git ignores.
Then it reads a few statements with it. The `python` and `frontend` stages run it, and so do the package builds.

* Studio cannot check or change PostgreSQL objects without it, so a package build stops when it fails.
* The pip package, one file for every system, does not hold it. Who installs Studio that way runs the script once.
* A new version: change the revision and the hash in the script, run it with `--schema` and run `tools/tests/test_postgresql_sql_tree.py`.
* Checked on Linux x86-64 only. The steps for Windows, macOS and Docker were written on 2 January 2027 and have not been run.
