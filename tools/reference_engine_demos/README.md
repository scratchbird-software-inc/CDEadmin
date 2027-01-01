# CDEadmin reference-engine demonstration estate

For a fresh developer machine, start with
[../../docs/DEVELOPER_SETUP.md](../../docs/DEVELOPER_SETUP.md),
[../../docs/AI_AGENT_TEST_ENVIRONMENT_SETUP.md](../../docs/AI_AGENT_TEST_ENVIRONMENT_SETUP.md), and the
[Windows/macOS/Linux development setup guide](../development/README.md).
They cover cloning `CDEadmin` + `ScratchBird-Notation`, installing native
clients, pre-pulling all **29 pinned Docker images** (`docker_images.py` /
`bash tools/development/dev.sh images` and `pull`), per-engine startup, and
creating isolated developer test databases (`create_test_database.py` /
`bash tools/development/dev.sh create-db`).

This directory contains the portable lifecycle, configuration, seed, and
verification materials for every CDEadmin reference engine except native
ScratchBird Engine. It creates the same field-service sample in each engine through
that engine's native client and data model. No database files, downloaded
images, credentials from a real system, logs, or generated binaries are
committed.

## Prerequisites

- Linux with Docker Engine and the Docker Compose v2 plugin
- Python 3.14 or a project-supported newer Python
- Go (used to build the repository's native TiKV helper)
- a C compiler and `make` (used to build the pinned SQLite reference CLI)
- MariaDB Connector/C development files (`libmariadb-dev` on Debian/Ubuntu)
  for the provider's native MariaDB Python driver
- enough free resources for the engine being tested

The estate is intentionally on-demand. Starting all distributed and analytical
products together requires substantial memory; normal development should start
and test one engine at a time.

## Bootstrap

From this directory, preferably in the same virtual environment as CDEadmin:

```bash
python3 -m pip install -r requirements.txt
python3 bootstrap.py
```

Or allow the bootstrap command to install the Python clients:

```bash
python3 bootstrap.py --install-python
```

Bootstrap performs these reproducible client-side steps:

1. downloads SQLite 3.53.0 source, verifies its pinned SHA-256, and builds its
   CLI under ignored `runtime/` state;
   > Added 2026-10-31: bootstrap also builds the running interpreter's own
   > SQLite when it is a pinned release (`SQLITE_RELEASES`; 3.53.1 for uv's
   > CPython 3.14), and any release named with `--sqlite-version`, each under
   > `runtime/sqlite-<version>`. Native schema binding needs a CLI that equals
   > the interpreter's SQLite; `tools/tests` selects that CLI when
   > `CDEADMIN_SQLITE_BINARY` is unset. The 3.53.0 reference build and
   > profile are unchanged.
2. tests and builds the TiKV client-go helper from the CDEadmin repository;
3. extracts the matching FoundationDB CLI and C client library from the pinned
   FoundationDB image;
4. extracts the Firebird 5.0.4 client library required by Firebird 4/5 service
   parameter blocks from the pinned Firebird image;
5. extracts the exact MariaDB 12.2.2 `mariadb`, `mariadb-dump`,
   `mariadb-upgrade`, `mariadb-binlog`, and `mariadb-admin` clients. The first
   three back the currently admitted logical backup, logical restore, and
   read-only server upgrade-requirement forms. The remaining tools are staged
   for later constrained provider workflows and are not advertised as active
   administration capabilities;
6. extracts the exact Cassandra 5.0.8 `cqlsh`, `nodetool`, and
   `sstableloader` distribution used by provider-owned administration forms.

> Added 2026-11-02: the bootstrap also extracts the exact MySQL Shell 9.7.0
> with its private OpenSSL 3.5.1. That OpenSSL now sits in
> `runtime/mysql/lib/mysqlsh`, which MySQL Shell's own RPATH searches, instead
> of `runtime/mysql/lib64` on `LD_LIBRARY_PATH`. The application, which
> launches MySQL Shell with a minimal environment, previously ran it without
> that OpenSSL, so its embedded Python could not import `ssl` and its plugins
> failed to load. Meanwhile `environment.sh` made the application's own
> interpreter load that OpenSSL, whose CA path is another host's. The
> bootstrap reads back the mapped OpenSSL files with no library path set, and
> re-extracts an install that still uses the `lib64` layout.

It also renders `runtime/connection_profiles.json` from the portable template.
Source `environment.sh` before starting CDEadmin when FoundationDB, Firebird,
MariaDB, or Cassandra administration tools are being tested so the extracted
native clients are discoverable.

Register all rendered profiles for an existing CDEadmin account with:

```bash
python3 register_demo_profiles.py --user user@example.com --dry-run
python3 register_demo_profiles.py --user user@example.com
```

Registration is idempotent, creates an online SQLite backup of the CDEadmin
configuration first, and enables every logical connector root for that user.
It never stores the demonstration passwords without the user's active master
password. Password-bearing engines therefore prompt on first connection; the
user can then choose whether to save the credential through CDEadmin's normal
encrypted-secret workflow.

## Lifecycle and data

List supported profiles and inspect current state:

```bash
python3 demo_estate.py list
python3 demo_estate.py status
```

Start, seed, verify, and stop one reference engine:

```bash
python3 demo_estate.py start firebird
python3 demo_estate.py seed firebird
python3 demo_estate.py verify firebird
python3 demo_estate.py stop firebird
```

For individual interactive QA, every connection profile also has an executable
lifecycle launcher under `lifecycle/`. The launcher resolves this directory
without depending on the caller's working directory and sources the required
client environment automatically:

```bash
./lifecycle/firebird.sh start
./lifecycle/firebird.sh status
./lifecycle/firebird.sh verify
./lifecycle/firebird.sh stop
```

Each launcher accepts `start` (or `startup`), `stop` (or `shutdown`), `restart`,
`status`, `seed`, `verify`, and `test`. With no action it starts its engine.
`test` starts the engine and performs its native verification while leaving it
running for UI QA. The script name is the exact profile engine ID shown by
`demo_estate.py list`; shared OpenSearch and YugabyteDB interfaces therefore
have explicit launchers even though each pair controls one deployment.

Run the destructive Firebird database-service form gate only against the
packaged disposable demo instance:

```bash
source environment.sh
CDEADMIN_FIREBIRD_DEMO_PASSWORD='CDEadminDemo-2026!' \
  python3 verify_firebird_services.py \
    --database-root /var/lib/firebird/data \
    --client-library runtime/firebird/lib/libfbclient.so.5.0.4 \
    --container cdeadmin-demo-firebird \
    --output evidence/firebird-service-forms-live.json
```

The verifier creates unique database and backup filenames, exercises the
normal-state service operations, drops every disposable database, removes its
backup files, and never writes the credential to evidence. Shadow activation
and nbackup fixup require separate fault-state fixtures and are intentionally
not asserted by this normal-state gate.

Run those two destructive fault-state fixtures separately. This creates a real
manual shadow and a real stalled filesystem-copy header, invokes the same
provider service callbacks used by CDEadmin, verifies both reopened databases,
and proves that nbackup fixup rejects a normal database:

```bash
source environment.sh
CDEADMIN_FIREBIRD_DEMO_PASSWORD='CDEadminDemo-2026!' \
  python3 verify_firebird_fault_services.py \
    --database-root /var/lib/firebird/data \
    --client-library runtime/firebird/lib/libfbclient.so.5.0.4 \
    --container cdeadmin-demo-firebird \
    --output evidence/firebird-fault-services-live.json
```

For browser-level completion evidence, use an isolated desktop configuration
clone and disposable server filenames. Omitting `--operation` runs all 19
normal-state service forms; repeating it selects an ordered diagnostic subset.
The orchestrator continues across operation failures, captures every rendered
state and native post-state, and removes all exact disposable files:

```bash
source environment.sh
CDEADMIN_FIREBIRD_DEMO_PASSWORD='CDEadminDemo-2026!' \
  python3 ../cdeadmin_firebird_ui_completed_orchestrator.py \
    --source-config-db /path/to/qa/runtime/cdeadmin.fdb \
    --desktop-user qa.cdeadmin@example.com \
    --database-root /var/lib/firebird/data \
    --client-library runtime/firebird/lib/libfbclient.so.5.0.4 \
    --container cdeadmin-demo-firebird \
    --evidence-root /path/to/evidence/firebird-completed \
    --manifest-output /path/to/evidence/screenshot_manifest.csv \
    --output /path/to/evidence/firebird-ui-completed-gate.json \
    --server-log /path/to/evidence/firebird-ui-server.log \
    --operation-log-root /path/to/evidence/firebird-completed/logs
```

The `start` and `stop` commands also accept `embedded`, `local`, or `all`.
`local` means the four relatively direct fixtures—Firebird, Redis, MongoDB,
and Cassandra—not operating-system services. To create and verify every sample
sequentially while stopping heavyweight engines between checks:

```bash
python3 demo_estate.py prepare all
```

Generated database files are stored under ignored `data/`; native round-trip
evidence is stored under ignored `evidence/`; downloaded or built client assets
and rendered profiles are stored under ignored `runtime/`. Named Docker volumes
retain server data across ordinary `stop`/`start` operations. These scripts do
not delete volumes.

## Opt-in TiDB components

Owner direction, 2026-10-29: TiCDC, BR and TiFlash are opt-in. They are not
part of `start all` and each needs the TiDB stack (`dev.sh start tidb`).

| Component | Start | Provides |
| --- | --- | --- |
| `tidb_ticdc` | `dev.sh start tidb_ticdc` | TiCDC server; `runtime/tidb_tools/cdc` runs the CLI inside it (route `ticdc_server` = `http://127.0.0.1:8300`, `ticdc_path` = that wrapper; `blackhole://` sinks for testing) |
| `tidb_br` | `dev.sh start tidb_br` | MinIO bucket `tidb-backups` on the demo network; `runtime/tidb_tools/br` runs BR v8.5.6 on that network (route `br_path` = the wrapper, `br_pd_addresses` = `cdeadmin-demo-tidb-pd:2379`, `br_storage_allowlist` = `s3://tidb-backups/`) |
| `tidb_tiflash` | `dev.sh start tidb_tiflash` | One TiFlash node (`config/tidb/tiflash*.toml`) |

The CLIs run on the demo network because the cluster advertises Docker
network names the host cannot resolve, and BR's storage must be reachable by
every TiKV store under the same address. The wrappers are demo plumbing, not
a deployment pattern.

TiFlash refuses to start below 12 GiB of Docker memory. In Docker Desktop's
8 GB VM, starting it beside the three TiKV stores (about 1.7 GiB each) got
stores OOM-killed (observed 2026-10-30); raise the Docker memory limit first.
`dev.sh stop tidb` stops the components too; `dev.sh status <component>`
reports each one.

## Profiles and ports

All network listeners bind only to `127.0.0.1`, except the TiKV peer address
that must be reachable by both its Docker containers and the host-native helper.
The rendered connection-profile file is the authoritative import/reference
artifact for the local estate. Demonstration credentials are deliberately fixed
and must never be reused outside this isolated local fixture.

OpenSearch native, SQL, and PPL profiles share one OpenSearch deployment.
YugabyteDB YSQL and YCQL profiles share one YugabyteDB deployment. They remain
separate profiles because CDEadmin exercises different protocols and object
models. The YCQL listener has native password authentication enabled so the
role, grant, and authentication surfaces can be tested honestly; its isolated
demo credential is `cassandra` / `CDEadminDemo-2026!`. Embedded SQLite and
DuckDB create project-local files. Vitess uses the checked-in Compose topology
under `config/vitess/`. TiKV uses the checked-in API-v2/TTL configuration under
`config/tikv/` and starts four exact 8.5.6 stores. That topology is required to
exercise native RawKV, TxnKV, TTL, Region placement, peer movement, and
reversible control-plane workflows.

The Cassandra demo is an authenticated three-node cluster. It binds each
node's CQL and JMX listeners to `127.0.0.1`, `127.0.0.2`, or `127.0.0.3` at
ports `19042` and `17199`. Both interfaces use the documented demonstration
credential `cassandra` / `CDEadminDemo-2026!`; CDEadmin retains those values
only through its normal encrypted secret workflow. Starting Cassandra may
replace an obsolete single-node demo container configuration, but retains and
reattaches its named data volume.

## Version and licensing policy

`engine_versions.json` records the pinned reference release for each product.
Images and upstream source are downloaded by the user from their publishers;
they are not redistributed in this repository. Their respective upstream
licenses and image terms apply. The Vitess Compose topology is adapted from the
Vitess 23.0.3 local example and remains subject to the Apache License 2.0; see
`VITESS_NOTICE.md`.

This fixture excludes native ScratchBird Engine by design. A future native fixture can
be added only when its engine and driver work has completed; legacy-interface
emulation must continue to be exercised as the corresponding reference engine,
without special-case behavior in CDEadmin.

## SQLite tracked versions

Owner direction, 2026-10-29: SQLite is supported from the floor declared in
`web/pgadmin/cdeadmin/ui_descriptors/sqlite/capabilities.json`
(`version_range.minimum`), with 3.53.0 as the reference profile. The provider
reads `web/pgadmin/cdeadmin/providers/sqlite/sqlite_dialect_versions.json`,
which records for every keyword, grammar production, function, pragma, data
type and result code the tracked versions it exists in. A running SQLite is
served from the greatest tracked version at or below it.

`sqlite_tracked_versions.json` lists each tracked version's source archive,
check-in and hashes. To add a version:

1. obtain and verify its source archive (check-in and `sqlite3.c` SHA3-256
   against that version's sqlite.org release log) and record it in
   `sqlite_tracked_versions.json`;
2. build a runtime with `build_sqlite_tracked_runtime.sh`, the one recipe all
   tracked versions share, so catalog differences come from SQLite rather than
   from build options;
3. run `generate_sqlite_dialect_inventory.py --version X` under a Python whose
   `_sqlite3` loads that runtime (`LD_LIBRARY_PATH`); the generator refuses a
   runtime of any other version;
4. under the same runtime, run
   `cdeadmin_relational_provider_live_verify.py --engine sqlite
   --dialect-qualification` and keep its output in
   `sqlite_qualification/live-X.json`; a contract-planned task is offered
   on a non-reference runtime only if it executed live on that runtime's
   tracked version;
5. merge every tracked inventory and live evidence file with
   `merge_sqlite_dialect_versions.py --inventory ... --live ...`.

To build every tracked version and the native helpers each supports, run
`python3 bootstrap.py --sqlite-tracked` (or `python3 sqlite_tracked.py`). It
downloads the archives listed in `sqlite_tracked_versions.json`, verifies
their SHA-256 and the amalgamation's SHA3-256, and builds under the ignored
`runtime/sqlite-tracked/<version>`; it needs `cc`, `cmake` and, for versions
built from full source, `tclsh` and `make`. The default bootstrap still builds
only the 3.53.0 reference.

Native helpers are built only for versions at or above their minimum (session
and array: 3.53.0; preupdate and recovery: 3.45.1). Each minimum is the oldest
tracked version whose headers the helper compiles against with no implicit
declarations and no unresolved SQLite symbols.

`python3 sqlite_version_matrix.py --python <interpreter> --output <dir>` runs
the SQLite tests once per tracked version with that version's library and
helpers. The interpreter's `_sqlite3` must link libsqlite3 dynamically; a
version it does not actually load is reported as not run, never as passed.
Managed interpreters that embed SQLite (for example uv's CPython) cannot run
the matrix.

Added 2026-11-02: `tools/tests/conftest.py` selects the tracked build for the
interpreter's SQLite version when the corresponding variable is unset:
`CDEADMIN_SQLITE_HEADERS` from `runtime/sqlite-tracked/<v>/include`, and
each of `CDEADMIN_SQLITE_{SESSION,ARRAY,PREUPDATE,RECOVERY}_LIBRARY` from
`runtime/sqlite-tracked/<v>/helpers` only if a child process shows that the
interpreter's `sqlite3` already maps exactly one libsqlite3 file and loading
the helper maps no other. An interpreter that embeds SQLite therefore keeps
skipping the helper suites with their stated reasons. Explicit settings win.
The Linux reference interpreter is built by `dev.sh interpreter`; see
`tools/development/README.md`.

The `tools/cdeadmin_sqlite_*` qualification gates qualify the 3.53.0
reference profile only. Other versions are qualified by the live task proof in
`sqlite_qualification/` and by this matrix.

Retiring older versions is an owner decision. `merge_sqlite_dialect_versions.py
--versioned <table> --retire-below X` drops tracked versions below `X` and the
records only they held, and raises the floor in the UI descriptor. Nothing is
pruned implicitly.
