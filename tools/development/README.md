# New-machine development setup: ScratchBird Studio CDE Administrator

For native Windows, Intel macOS and Apple Silicon macOS development, use
[Native development setup and GitHub qualification](NATIVE.md). The guide below
describes the existing Linux-hosted reference estate and its WSL/remote wrappers.

This is the setup guide for a developer with a fresh checkout, not a production
deployment guide. It includes the Python application, built browser UI, native
client tools, and reference-engine Docker samples. Native ScratchBird Engine is excluded.
The scripts reuse the existing engine-specific fixtures rather than creating a
second, incompatible Compose stack.

## Docker Compose (web + optional databases)

For a containerized loopback stack with `web/pgadmin` bind-mounted for live edits, see
[docker/README.md](docker/README.md) and run `docker compose -f docker-compose.dev.yml up --build`
from the repository root. This path installs `requirements.txt` in the image and is
complementary to the full Linux `dev.sh` workflow below.

## 1. Choose where the workspace runs

| Host | Full-estate execution environment | Launcher |
| --- | --- | --- |
| Linux x86_64 | Ubuntu 24.04 x86_64, local Docker Engine | `bash tools/development/dev.sh` |
| Windows x86_64 | Ubuntu 24.04 under WSL2; application and Docker in Linux | `dev.ps1`, or the Linux launcher in WSL |
| macOS Intel | Ubuntu 24.04 x86_64 VM or remote x86_64 Linux machine | `remote.py` over SSH, or Linux launcher inside VM |
| Apple Silicon / Windows ARM / Linux ARM | Remote x86_64 Linux development machine recommended | `remote.py` |

Decision rule: use `dev.sh` for the Linux reference estate (including WSL2/VM
guests); use `native.py` and NATIVE.md for host-OS development on Windows and
macOS.

The existing bootstrap extracts Linux `.so` libraries and executable clients.
Native PowerShell/macOS Python cannot load them. An ARM guest with amd64 Docker
images alone does not solve host-client architecture or CPU instruction-set
compatibility. Full amd64 emulation is not qualified by this guide.

These are deployment instructions, not a claim that every engine has passed on
each host. Wrapper unit tests do not substitute for fresh-machine acceptance.
Linux is the current implementation baseline. Run the acceptance checklist below
on each developer's WSL/VM, especially distributed-engine network tests.

Use a local disk inside the Linux guest for the checkout and data. On WSL prefer
`/home/<user>/src/CDEadmin`, not `/mnt/c/...`. Use a remote IDE/SSH or WSL integration
to edit those files. Run Git, Python, Node, Go and Docker commands in that same
Linux environment. Never reuse another machine's `.venv`, `node_modules`,
configuration database, generated client libraries, or rendered profile paths.

Planning allowance: 8 vCPUs, 32 GiB RAM and 100+ GiB free disk is a reasonable
starting point for sequential engine testing, not a measured minimum or a promise
that every engine can run simultaneously. Images, source builds and evidence grow
over time. Start one engine at a time.

## 2. Prepare the host/guest

### Linux and Ubuntu guests

Install Docker Engine and Compose v2 following the
[official Ubuntu instructions](https://docs.docker.com/engine/install/ubuntu/).
Allow your developer account to use Docker according to local security policy;
Docker access is highly privileged. Do not run the application with sudo.

Install the native build prerequisites in Ubuntu. Ubuntu 24.04's system Python
is older than ScratchBird Studio's Python 3.14 minimum; use a separate CPython 3.14
installation for the application. Keep the system Python for Ubuntu tools.

```bash
sudo apt update
sudo apt install git ca-certificates curl build-essential pkg-config \
  python3 python3-venv python3-dev libpq-dev libkrb5-dev \
  libmariadb-dev libmariadb-dev-compat libssl-dev libffi-dev \
  libsnappy-dev zlib1g-dev libreadline-dev tcl-dev default-jdk \
  libtommath1 libncurses6
```

Install Node.js 22 LTS with Corepack (the tested line is 22.22.x), and Go **1.25.5
or newer**. Go's minimum comes from the checked-in TiKV helper's `go.mod`, not the
Ubuntu package version. Follow [Node downloads](https://nodejs.org/en/download)
and [Go installation](https://go.dev/doc/install). If Corepack is absent, install
it using your Node installation's supported mechanism. Do not upgrade the Yarn
lockfile: `web/package.json` declares the required package manager version.

Validate tools:

```bash
docker version
docker compose version
node --version
corepack --version
go version
javac -version
```

For OpenSearch, check the Docker daemon host's map-count limit:

```bash
sysctl vm.max_map_count
# If below 262144, and approved for this development host:
sudo sysctl -w vm.max_map_count=262144
```

Persist that setting using your system's sysctl configuration if needed. See
[OpenSearch host settings](https://docs.opensearch.org/latest/install-and-configure/install-opensearch/docker/).
The setup scripts do not alter kernel settings or disable swap globally.

### Windows

In an Administrator PowerShell terminal:

```powershell
wsl --install -d Ubuntu-24.04
wsl --list --verbose
```

Restart Windows if requested and complete Ubuntu user creation. Use WSL version 2.
See [Microsoft's WSL instructions](https://learn.microsoft.com/en-us/windows/wsl/install).
For the closest full-estate topology to native Linux, install Docker Engine inside
the Ubuntu distribution and use its local Unix socket. Ensure its Docker service
is running. Do not simultaneously enable Docker Desktop integration for that
distribution and run a second Docker Engine there.

Docker Desktop's WSL2 integration is another option for basic fixtures; follow
[Docker's WSL2 instructions](https://docs.docker.com/desktop/features/wsl/).
Do not assume it validates TiKV's advertised peer addresses or every multi-node
topology. If those tests fail across the Desktop VM boundary, use the local
Linux-daemon topology or a remote Linux machine instead of exposing all ports.

Clone and perform steps 3–7 in Ubuntu. Optionally invoke the same stages from
PowerShell using a host-accessible copy of the checked-in launcher:

```powershell
& '\wsl.localhost\Ubuntu-24.04\home\alice\src\CDEadmin\tools\development\dev.ps1' `
  -Repository /home/alice/src/CDEadmin doctor
```

Replace the Linux username/path. The wrapper does not install WSL or Docker and
does not change execution policy. If policy blocks the script, run the Linux
commands in Ubuntu rather than disabling organization security policy.

### macOS and remote Linux

Create an Ubuntu 24.04 **x86_64** VM on an Intel Mac, or provision an x86_64 Linux
development machine. For Apple Silicon use a remote x86_64 machine unless you are
explicitly qualifying full-system emulation. Install SSH on the guest and use
key-based authentication. Clone into the guest and perform the Linux setup there.

From a host checkout with Python 3 installed:

```bash
python3 tools/development/remote.py developer@vm-host /home/developer/src/CDEadmin doctor
python3 tools/development/remote.py developer@vm-host /home/developer/src/CDEadmin run
```

In a second host terminal, forward only the application port:

```bash
ssh -N -L 127.0.0.1:5051:127.0.0.1:5051 developer@vm-host
```

Then browse to `http://127.0.0.1:5051`. Database connections originate in the Linux
guest, so profiles remain `127.0.0.1` **inside the guest**, not the Mac's IP address.
Do not point the host checkout at a remote Docker daemon: bootstrap bind mounts
and extracted native libraries belong on the Docker host. The SSH launcher runs
the whole workflow there instead.

## 3. Clone and check prerequisites

For the complete single-page onboarding reference — including the **full 29-image
Docker catalog**, **Electron desktop setup**, and **processes for creating new
test databases** — see [../../docs/DEVELOPER_SETUP.md](../../docs/DEVELOPER_SETUP.md) and [../../docs/AI_AGENT_TEST_ENVIRONMENT_SETUP.md](../../docs/AI_AGENT_TEST_ENVIRONMENT_SETUP.md).

In the Linux execution environment, clone **both** `ScratchBird-Studio` and the mandatory
public `ScratchBird-Notation` (`sbnd_v1.00`) sister repository side by side:

```bash
mkdir -p ~/src
cd ~/src
git clone https://github.com/scratchbird-software-inc/ScratchBird-Studio.git
git clone https://github.com/scratchbird-software-inc/ScratchBird-Notation.git
cd ScratchBird-Studio
git rev-parse HEAD
export SCRATCHROBIN_PYTHON=/absolute/path/to/python3.14
bash tools/development/dev.sh doctor
```

Set `SCRATCHROBIN_PYTHON` to a standard CPython 3.14 interpreter installed
from Python.org, a distribution package or a managed Python installation.
For example, with [uv](https://docs.astral.sh/uv/guides/install-python/) on
Linux, run `uv python install 3.14` and set the variable to the output of
`uv python find 3.14`. The launcher uses that interpreter to create its
virtual environment. Preserve the variable for later `dev.sh` commands.
The separate `python3.14t` build is still an unqualified full-product
target; see the [Python runtime policy](../../docs/en_US/python_runtime_policy.rst).
Running the whole test suite with no skips needs the reference interpreter
(`dev.sh interpreter`, below), not a managed one, and `bash
tools/development/test.sh` to run it: the script sets `LD_LIBRARY_PATH` to the
tracked SQLite 3.53.0 library and selects the pinned Firebird 5.0.4 runtime.
For SQLite, confirm that the selected interpreter reports exactly SQLite
3.53.0 before running its provider tests. A managed Python build can embed a
different SQLite version; see the
[SQLite driver contract](../../docs/en_US/sqlite_driver_development.rst).

> Superseded 2026-10-29 (owner direction): SQLite is admitted from the declared
> floor (3.35.0), with 3.53.0 as the reference profile; the exact-3.53.0 rule
> above is kept as history. Reference qualification still uses 3.53.0. To test
> other versions, build them with
> `python3 tools/reference_engine_demos/bootstrap.py --sqlite-tracked` and run
> `tools/reference_engine_demos/sqlite_version_matrix.py` with an interpreter
> whose `_sqlite3` links libsqlite3 dynamically; see
> `tools/reference_engine_demos/README.md`.
>
> Added 2026-10-31: uv's CPython 3.14 embeds SQLite 3.53.1, so it is not the
> 3.53.0 reference interpreter and the exact-3.53.0 qualification gates refuse
> it. `tools/reference_engine_demos/bootstrap.py` builds a matching 3.53.1 CLI
> beside the reference build so its native schema-binding tests can run.
>
> Added 2026-11-02: on Linux, build the reference interpreter with
> `bash tools/development/dev.sh interpreter`. It builds CPython 3.14.8
> (hash-checked source) into `.native/python` with `_sqlite3` linked to the
> tracked SQLite 3.53.0 library (`runtime/sqlite-tracked/3.53.0`, built
> first if absent) through RUNPATH. It accepts the build only after the new
> interpreter maps exactly that library file at 3.53.0 with the session,
> preupdate, carray, dbpage and dbstat options, and it refuses to replace an
> existing `.native/python`. Then set
> `SCRATCHROBIN_PYTHON=$PWD/.native/python/bin/python3.14` and run the
> `python` stage into a fresh `.venv`. OpenSSL is the host's system library.
>
> Updated 2026-11-02: the build now uses `--enable-optimizations --with-lto`
> (profile-guided and link-time optimisation, as release CPython builds do),
> and the read-back checks that the built interpreter was configured with
> both. Without them a CPU-bound loop ran about 40% slower than on uv's
> release build (1.8 s against 1.3 s); with them it takes about 1.5 s. An
> interpreter built without them no longer matches the stage's inputs and is
> refused rather than reused. The profiling run makes the build take longer.
> The application's 8-second startup budget
> (`test_live_quality_gate_meets_startup_and_performance_budgets`) is missed
> on this host with every interpreter tried, uv's included (about 9.1 to
> 9.6 seconds), so that failure is not caused by the interpreter build.
> Corrected later on 2026-11-02: that miss came from running the tests with
> `TMPDIR` on an encrypted ext4 disk. The measurement creates a fresh
> application database under `TMPDIR`; with the default tmpfs `/tmp` the
> same test passes in about 3 seconds on the optimised interpreter.
> `manage.py` itself needs Python 3.14, so on a host without one run the
> stage with `SCRATCHROBIN_PYTHON` set to any CPython 3.14 (for example one
> installed by uv); the interpreter it builds is still the tracked 3.14.8.

Use the team's release/branch/commit if different. Record the commit for QA.
`doctor` checks tools, versions, CPU/OS and Docker access without installing
anything. A pass is not a dependency ABI check or an engine qualification result.

## 4. Install application dependencies and build

```bash
bash tools/development/dev.sh python
bash tools/development/dev.sh frontend
bash tools/development/dev.sh clients
```

The SBN freshness protocol (see the repository `AGENTS.md`) is automated on
this path: `frontend` refreshes the consumed SBN runtime/tool snapshot before
building. To refresh explicitly — required before any direct webpack, pytest
or Jest invocation — run:

```bash
bash tools/development/dev.sh ddn
```

- `python` creates a repository-local `.venv`, installs the application and demo
  requirements together, builds the corrected native MySQL connector, and runs
  `pip check`. It does not use `pip --user` or
  modify global Python packages. Dependency conflicts are failures, not ignored.
  The connector build verifies the pinned official Connector/Python26.7.0 source
  and MySQL9.7.0 SDK packages, applies the repository's native query-attribute
  correction and checks the installed ABI/client version. Automatic SDK
  extraction supports Linux x86_64 with glibc2.39+ and `dpkg-deb`; it does not
  install OS packages or start a server. Another matching native SDK can be
  selected with `SCRATCHROBIN_MYSQL_CAPI=/absolute/sdk/path`. A compiler, Python
  headers, setuptools, wheel, packaging and Git are required for this build.
  Temporary source/SDK/build files are removed. `.devstate/mysql-driver.json`
  records the current installed extension and input hashes; one bounded failure
  log is retained if compilation fails. Repeated setup reuses a matching receipt
  only after checking the installed extension bytes and native version/ABI.
  Added 2026-11-02: it also installs `web/regression/requirements.txt` and
  `pytest==9.2.0` in the same resolution, then replaces the stock MariaDB
  pin with the patched same-version wheel built by
  `tools/cdeadmin_build_mariadb_driver.py` (hash-checked archive, temporary
  build outside the repository) before `pip check`. `dev.sh` runs the
  `interpreter` and `python` stages without sourcing
  `tools/reference_engine_demos/environment.sh`: that file puts MySQL Shell's
  private OpenSSL 3.5.1 on `LD_LIBRARY_PATH`, whose CA path
  (`/etc/pki/tls/cert.pem`) is absent on Debian/Ubuntu hosts, so HTTPS
  downloads failed certificate verification. Run setup from a shell that has
  not sourced that file.
  Updated 2026-11-02: `environment.sh` no longer carries MySQL Shell's
  OpenSSL (it sits beside MySQL Shell's other private libraries; see
  `tools/reference_engine_demos/README.md`). The split remains so setup
  stages load none of the engine runtime's private libraries.
- `drawing` compiles the C++ part of the diagram drawing (needs `cmake` and a C++ compiler). Without it diagrams are drawn by the Python code, more slowly.
- `frontend` refreshes the consumed SBN snapshot (the `ddn` action), runs `drawing`, then uses
  `corepack yarn install --immutable`, compiles the theme, and
  builds production assets. Peer warnings must be assessed separately from a
  successful build. Do not use a blind Yarn upgrade or `npm audit fix --force`.
- `clients` downloads/builds pinned native tools, checks the SQLite source hash,
  extracts matching Docker-image clients, builds fixture helpers, and renders
  `tools/reference_engine_demos/runtime/connection_profiles.json` with this
  checkout's absolute paths. This requires network access and substantial disk.

The demo requirements deliberately pin `firebird-driver==1.10.11`; do not
independently upgrade to 2.x in this shared environment without resolving its
protobuf requirements against the cloud/vector clients. The combined install is
the authoritative check. The native Firebird client is separately versioned.

For logs, use Bash pipefail and tee, for example:

```bash
mkdir -p .devstate/logs
set -o pipefail
bash tools/development/dev.sh clients 2>&1 | tee .devstate/logs/clients.log
```

Do not pipe interactive account setup through a logger or place login passwords
on command lines. Do not commit logs containing private connection information.

## 5. Configure and create the developer account

```bash
bash tools/development/dev.sh configure
bash tools/development/dev.sh init
```

`configure` exclusively creates `web/config_local.py` from the checked-in example.
It **refuses to overwrite an existing file**. Review an existing configuration
manually, particularly absolute paths, port, server mode and debug mode.
The example places application data under `.devstate/application`, binds HTTP to
loopback port 5051, enables login and encrypted password saving, and disables
debug mode. It requires no `/var/lib` or `/var/log` permissions.

`init` runs `web/setup.py setup-db` and prompts for the initial application email
and password. These are **not** database demo credentials. Use a personal test
account and a unique password. On first engine connection follow the application's
master-password flow before saving credentials. Do not copy another developer's
configuration SQLite database, cookies or encrypted password store.

## 6. Create, verify and register samples

Begin with PostgreSQL:

```bash
bash tools/development/dev.sh start postgresql
bash tools/development/dev.sh seed postgresql
bash tools/development/dev.sh verify postgresql
bash tools/development/dev.sh register --user developer@example.com --dry-run
bash tools/development/dev.sh register --user developer@example.com
bash tools/development/dev.sh run
```

Use the email created in step 5. Registration backs up the config database, adds
the profiles/database targets and enables connector roots. It does not start all
engines, prove connectivity, or silently save their passwords. Register before
starting the web process, or close it first. Rerunning registration may restore
fixture settings; back up local customizations beforehand.

Browse to `http://127.0.0.1:5051`, log in, and expand PostgreSQL → localhost →
`cdeadmin_demo`. For this fixture: host `127.0.0.1`, port **55432**, username and
database **cdeadmin_demo**, password **CDEadminDemo-2026!**.

For all reference samples, inspect or pre-pull pinned Docker images first, or run
sequential preparation when sufficient resources and download time are available:

```bash
# Inspect local status of all 29 pinned Docker images and pre-pull a group:
bash tools/development/dev.sh images
bash tools/development/dev.sh pull core

# Prepare and verify every reference sample sequentially:
bash tools/development/dev.sh prepare all

# Create an isolated developer test database without modifying cdeadmin_demo:
bash tools/development/dev.sh create-db \
  --engine postgresql \
  --name dev_feature_test \
  --seed \
  --register-user developer@example.com
```

### One-command demo (owner request, 2026-11-27)

`tools/development/demo.sh` starts the engines, seeds them, registers every
demonstration profile and runs the application, and takes it all down again.
It runs the application in desktop mode on its own state directory,
`.devstate/demo` (git-ignored), so it never touches another configuration.

```bash
bash tools/development/demo.sh up                       # core engines + Electron
bash tools/development/demo.sh up --mode web            # the web UI: http://127.0.0.1:5051/?key=cdeadmin-demo
bash tools/development/demo.sh up --engines all         # every engine (needs a lot of memory)
bash tools/development/demo.sh up --engines firebird,mariadb --no-seed
bash tools/development/demo.sh status                   # application and every engine
bash tools/development/demo.sh logs -f
bash tools/development/demo.sh restart                  # application only
bash tools/development/demo.sh down                     # stop the application
bash tools/development/demo.sh down --engines           # ... and the engines this tool started
bash tools/development/demo.sh down --all               # ... and every demonstration engine
bash tools/development/demo.sh engines start mysql      # engines only (core | files | all | NAME,NAME)
```

`core` is SQLite, DuckDB, Firebird, PostgreSQL, MySQL and MariaDB. The application opens at its sign-in page: sign in
to the demo vault with the user `up` prints (it is the configuration database's own user, `Dalton@local.invalid`
or `cdeadmin@localhost` on a clean state directory) and the password and database key `CDEadminDemo-2026!`. The
demonstration engine passwords are saved in it (tested against each running engine when saved), so connecting does
not prompt. `--timing [SECONDS]` logs slow requests as `SLOW` lines and `--profile PATH` prints a cProfile of the
requests whose path contains PATH; `--engines` limits what is registered and shown as well as what is started. Engines are
seeded on first start only. The first `up` creates the configuration database and
registers the profiles; later runs re-register idempotently (use `--no-register`
to skip). Add `--master-password` to require a master password as a real install
does; by default it is off so the demo opens without a prompt. Engines that need
a password prompt for it on first connection (see the engine tables below).
Electron needs a desktop session (`DISPLAY` or `WAYLAND_DISPLAY`) and the SUID
`chrome-sandbox` that `dev.sh doctor` checks; the Wayland "Vulkan" line in the
log is a harmless Chromium warning.

Manual start, without the script:

To run the **Electron desktop application** instead of browser-only mode:

```bash
cd runtime
corepack yarn install
sudo chown root:root node_modules/electron/dist/chrome-sandbox
sudo chmod 4755 node_modules/electron/dist/chrome-sandbox
source ../tools/reference_engine_demos/environment.sh
corepack yarn start
```

This seeds/verifies each logical profile, collects failures, and stops network
fixtures between checks. It does **not** leave every server running. Seeding can
recreate fixture objects or overwrite sample rows: use only disposable demos,
never point these commands at production or valuable custom data.

## 7. Daily per-engine lifecycle

```bash
bash tools/development/dev.sh list
bash tools/development/dev.sh start firebird
bash tools/development/dev.sh seed firebird
bash tools/development/dev.sh verify firebird
bash tools/development/dev.sh status firebird
bash tools/development/dev.sh stop firebird
# Stop all project demo services; does not delete volumes:
bash tools/development/dev.sh stop all
```

Substitute any ID returned by `list`. This includes all 26 logical profiles for
the 25 reference entries (YugabyteDB has YSQL and YCQL). OpenSearch SQL/PPL shares
the OpenSearch deployment; YugabyteDB YSQL/YCQL share another. Stopping either
shared interface stops that deployment. SQLite and DuckDB are embedded files,
not Docker servers. Closing ScratchBird Studio does not stop Docker demos.

Existing individual launchers also remain available, e.g.
`bash tools/reference_engine_demos/lifecycle/postgresql.sh start` after activating
`.venv`. `test` in those launchers means start+verify, **not seed**.

For engine-specific ports, usernames, passwords, paths, secondary endpoints and
tool settings see the checked-in
[profile template](../reference_engine_demos/connection_profiles.template.json)
and the generated `runtime/connection_profiles.json`. The rendered file is the
local source of truth. Firebird's database path is a path **inside its container**;
SQLite/DuckDB paths are files **in this checkout**. Profiles without a password
use their explicitly configured demo authentication mode; do not invent one.
Images and exact versions are recorded in
[engine_versions.json](../reference_engine_demos/engine_versions.json).

## 8. Verify a working tree

`make verify` (or `python3 tools/cdeadmin_verify.py`) is the one entry point.
Run it with the project's Python 3.14 environment active (`source
.venv/bin/activate`; the gates call `python3` from `PATH`). Pick tiers:

```bash
make verify                                   # quick
make verify TIERS="quick unit"                # + check-gates, all Python and Jest tests
make verify TIERS=live ENGINES=dolt,tidb      # engine round trips on the demos
make verify TIERS=browser                     # sandboxed launcher in a headless browser
python3 tools/cdeadmin_verify.py --tier live --engines immudb --allow-permanent
```

| Tier | Runs | Proves | Does not prove |
| --- | --- | --- | --- |
| quick | preflight, SBN refresh, descriptor gate, ESLint and pycodestyle on files changed against upstream, family render suite | the tree is consistent and every engine form renders | behaviour against a server |
| unit | quick, `make check-gates`, every `tools/tests` test (as `native_verify.py` runs them), the whole Jest suite | unit and contract behaviour | live engines; browser behaviour |
| live | per engine: start its demo if needed, verify it, run `test_ui_descriptor_roundtrip_<engine>.py` with settings from the demo profiles | forms plan, apply and read back on the reference demo | other versions and topologies |
| browser | `native_verify.py`'s sandboxed launcher (own data directory and port) and headless browser | the built workbench mounts without console errors | that any form works; it uses the last bundle built |

Rules the runner keeps:

- The SBN refresh runs first: `AGENTS.md` requires it before any test run that
  validates a commit. `--skip-ddn` is allowed, but the report then says the run
  does not validate a commit. If the refresh changes vendored files, the report
  says so; commit them separately.
- One demo at a time. A demo the run did not start is never stopped. Engines
  whose tests leave objects the engine cannot remove (immudb users; XTDB users
  and tables) run only with `--allow-permanent`. An engine with no round-trip
  test is reported as a gap, not a pass.
- Failures are compared with `tools/cdeadmin_verify_known_failures.json`. A new
  failure fails the run. A listed failure that passes is reported for removal.
  The list is edited by hand only: each entry needs `id`, `error`, `date` and
  `reason`. The run writes `proposed_known_failures.json` and never adds entries
  itself. Open known failures appear in the verdict; "no new failures" is not
  "passed".
- A Jest suite that fails in the parallel run and passes alone is reported as
  flaky, never as passed.

Each run writes `.devstate/verify/<UTC time>/report.md`, `report.json` and one
log per stage. The report is evidence for the owner to review, not a completion
claim.

## Isolation, networking and persistence

- Demo credentials are public test credentials. Several engines intentionally
  disable authentication/TLS for local fixtures. Do not expose them to a LAN.
- Ports normally bind to loopback. TiKV is an exception: its advertised peer
  address must be reachable both from containers and the Linux host. Inspect the
  generated topology and restrict host/network access before starting it.
- The checkout, Docker daemon and native Python clients must share the documented
  Linux execution environment. A container's localhost is not the host's.
- Cassandra uses additional loopback addresses `127.0.0.2` and `127.0.0.3`. Do not
  collapse these to one endpoint when diagnosing discovery.
- The fixtures use fixed names and ports: one demo estate per Docker daemon.
  Separate checkouts on one daemon are not independent estates.
- Named Docker volumes survive stop/start; embedded files are under
  `tools/reference_engine_demos/data/`. Bootstrap assets/profiles are in
  `runtime/`; verification artifacts are in the sibling `evidence/` directory.
- `.venv`, `.devstate`, config overrides and demo generated state are ignored by
  Git. Do not run `docker system prune --volumes` as a troubleshooting shortcut.
- Scripts may replace obsolete *demo container definitions*, retaining their
  volumes. Read the engine README before applying them to an existing estate.

## Troubleshooting and acceptance

| Symptom | Check/action |
| --- | --- |
| Docker unavailable | Start the daemon, check `docker context show`, permissions and WSL integration. Do not run the app as root. |
| Port occupied | Inspect `docker ps` and `ss -ltn`; stop the conflicting owned demo. Changing a port requires coordinated fixture/profile changes. |
| `mariadb_config` or `pg_config` missing | Install the corresponding development packages before the Python stage. |
| Python dependency conflict | Use the project `.venv` and combined requirements. Preserve pip output; do not silently downgrade global packages. |
| Native library cannot load | Use x86_64 Linux, run clients stage, use `dev.sh run`; inspect `ldd` for missing libraries on the named failing binary. |
| Server running but no sample | Run `seed ENGINE`, then `verify ENGINE`; starting alone does not populate it. |
| Wrong password with an old volume | Initialization environment variables do not reset an existing database user's password. Preserve data and inspect that fixture; do not delete the volume blindly. |
| TiKV/cluster discovery fails in a VM | Check advertised addresses, guest routing, Docker bridges and firewall. Passing a TCP check on one port is insufficient. |
| UI not updated | Rerun frontend stage, restart the Python process, hard reload, reopen existing forms. |
| `/var/log` permission error | Review `web/config_local.py`; use the template's user-owned paths. |
| Save password unavailable | Check master-password/session policy and connection state. Do not disable encryption to work around it. |

Before calling a new workstation ready, record: commit, OS/architecture, tool
versions, `pip check`, build result, per-engine verification results, and browser
login/connector/database/query checks. Where supported, test an edit with rollback
and a separate committed edit against disposable sample rows. An engine-native
verification pass does not certify every UI form or every provider feature.

This guide does not perform a fresh install on Windows/macOS on your behalf.
Those host paths and every requested engine must be verified on the target
machine. Missing prerequisites or failed engines are blockers, not passes.
