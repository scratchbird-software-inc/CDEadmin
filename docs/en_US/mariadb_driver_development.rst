MariaDB driver development and platform handoff
===============================================

*Vendor-CLI status note added 17 December 2026. Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked against the pins and tooling that day: the engine version equals `tools/reference_engine_demos/engine_versions.json`; each driver version named equals its pin (`requirements.txt`, `tools/reference_engine_demos/requirements.txt`, the provider's approved-version set) and the installed package; every script path named exists. The functional checklists, receipts, platform steps and behaviour described were not re-run.*

Full engine acceptance is governed by ``mariadb_functional_completion.rst``.
Driver qualification alone does not close that checklist.

Scope and native dependencies
-----------------------------

ScratchBird Studio uses MariaDB Connector/Python 1.1.14 with MariaDB Connector/C and
qualifies against MariaDB 12.2.2. MariaDB retains its own connector, TLS and
authentication options, native types, catalogs, administrative forms and command
line tools. MySQL-only options are not exposed as MariaDB options.

The native connector requires two fidelity corrections: preservation of zero
and partial temporal values, and propagation of errors in later result sets.
A stock ``mariadb==1.1.14`` installation is insufficient. The reproducible build
below applies the narrowly scoped patch retained in ``tools/driver_patches/``.
The version string remains 1.1.14; the build receipt's source, patch and wheel
hashes identify the actual build. Query cursors check for the opt-in extension.
Catalog cursors keep normal Python conversion. Keep the matching Connector/C
runtime available to the application; do not interchange its ABI arbitrarily.

The earlier Linux native receipt used Python 3.12.3; it is historical, because the
project's minimum is now Python 3.14 (:doc:`python_runtime_policy`). Use the project's
supported Python version and qualify a different Python/ABI combination with its own receipt.
Windows developers need the project's supported Python and Node toolchains,
Git, Python development headers, Visual Studio C++ Build Tools and the matching
architecture of MariaDB Connector/C development/runtime files. Configure
``MARIADB_CC_INSTALL_DIR`` according to the connector's bundled build
configuration. macOS developers need Xcode command-line tools and a matching
MariaDB Connector/C installation exposing ``mariadb_config`` on PATH. Linux
uses its compiler, Python development package and Connector/C development
package. The upstream source's build configuration remains authoritative for
platform library discovery. Use a project virtual environment and install
``pip``, ``setuptools``, ``wheel`` and ``packaging`` there.

Building the native extension
-----------------------------

Download the official MariaDB 1.1.14 source distribution from PyPI into the
external project work area. Its SHA-256 must be
``e6d702a53eccf20922e47f2f45cfb5c7a0c2c6c0a46e4ee2d8a80d0ff4a52f34``.
The build tool rejects different archives, applies the exact patch with Git,
builds outside the repository and retains source, logs and a wheel receipt::

   python -m tools.cdeadmin_build_mariadb_driver --archive <mariadb-1.1.14.tar.gz> --output <new-external-build-directory>
   python -m pip install --no-deps --force-reinstall <resulting-wheel>

Do not subsequently replace that wheel with the stock same-version package.
Distribute the corresponding patched source and upstream license notices with
any redistributed binary as required by the connector license. The patch and
its provenance are described in ``tools/driver_patches/README.rst``. Wheel
construction alone does not qualify a platform.

Native qualification
--------------------

Use a disposable MariaDB 12.2.2 server and an account authorized to create and
remove uniquely named test databases, routines and tables and cancel its own
queries. Set PYTHONPATH to the repository's ``web`` directory. Create a route
JSON containing native host/port/user/TLS options, without credentials or an
existing database. Invoke::

   python -m tools.cdeadmin_mariadb_driver_platform_gate --route <route.json> --evidence <new-external-evidence-directory>

The tool prompts for the password without logging it; ``--no-password`` is only
for an explicitly passwordless fixture. It creates and removes its own schemas
and records platform, Python, connector versions, TLS observation, source hashes,
checks and failures. It does not weaken supplied TLS options to inject faults.
Run on Windows and macOS with the actual packaged application environment.
Receiving teams own their native receipts and UX/QA acceptance; defects in these
low-level drivers return to this workstream. Linux receipts do not prove those
platforms or enterprise authentication deployments.

The owned-container gates independently cover private pools and credential
rotation, exact temporal/numeric/binary values in both protocols, ordered native
result sets, bounded pages, later-result errors, cancellation, lost COMMIT replies,
TLS 1.2/1.3 and certificate rejection, compression, host-list failover and native
LOCAL import enable/disable. Their entry points are the MariaDB driver,
connection_ownership, execution, tls, connection_modes and local_infile tools in
``tools/``. Each accepts an external evidence directory and removes its own
container. Docker and OpenSSL are needed for those owned-container fixtures,
not for the portable platform gate.

Behavior surfaced for UX
------------------------

Query forms accept named objects and positional parameter arrays. Use typed
``integer``, ``decimal`` or ``base64`` envelopes for values that cannot be safely
represented in browser JSON. Integer envelopes outside native signed/unsigned
64-bit range bind as exact DECIMAL to prevent binary-protocol truncation.
Unsafe-size integers and decimal results remain
strings; binary results retain base64 data and byte length. Native column
metadata and duplicate labels are retained under distinct column identities.
Temporal results remain exact native text, including zero dates and extended
negative TIME. Connector/Python's connection character set is UTF8MB4; the
provider does not offer a fictitious alternate-charset connection setting.

The workspace polls bounded result pages, identifies each result set and offset,
and preserves displayed pages when a later error arrives. One oversized row
can exceed a page's byte budget; this is not a chunked BLOB interface. Transaction
controls cannot race an active worker. A lost finality response yields unknown
state, blocks reuse and never replays the operation, even if another session
can independently observe committed work. Close the unknown session and perform
explicit reconciliation before deciding on a new operation.

Pool names are provider-local. Changed credentials or connection defaults retire
the old generation while leased connections finish on their original attachment.
Rollback/reset failures discard the connection. Native reset is followed by
restoration of the configured database/autocommit and initial command. Automatic
reconnect is rejected; failover applies before session establishment only.

MariaDB native LOCAL import supports its own Boolean switch; MySQL's optional
path-restricted import setting is not advertised for this connector. Native
administrative executables (``mariadb-backup``, ``mariadb-binlog``, ``mariadb-upgrade``,
the offline Aria/MyISAM/InnoDB file tools and ``mariadb-slap``) remain separately installed
MariaDB tools and keep their existing grants/workspace restrictions. Under the owner's
rule that vendor-CLI dependence is work in progress, the operations that call them are
in progress until native replacements exist; ``check_upgrade_required`` has only been
round-tripped against exact 12.2.2 tools. These driver receipts do not claim
blanket console, management workflow or platform UX acceptance.

Original-session diagnostics and passive status
-----------------------------------------------

Session opening captures the native server UID and connection ID once. Query
execution checks the connector's local connection ID without an identity query
on the user's session. Cancellation retains its separate authenticated control
connection and instance check. A decoded native ERR ends its command without a
recovery PING; transport/local protocol failures continue to block reuse.

Automatic transaction observations use native protocol status without PING or
SQL getters. They do not check present server availability. ERR packets lack
fresh policy flags, including when a routine changes autocommit before failing.
The editor keeps that policy unknown and disables its toggle, but permits native
diagnostic SQL on the usable original session. A later acknowledged command
supplies fresh status. Explicit transaction changes remain serialized with query
execution; uncertain finality is never replayed.

The pinned MariaDB 1.1.14 connector patch checks native text and binary fetch
return codes. Native error packets are raised with their real errno/SQLSTATE
by fetchone, fetchmany and fetchall; they are not successful end-of-rows. The
driver advertises the read-only ``cdeadmin_checked_fetch_errors`` cursor
capability. Provider admission and native environment verification require it.
Existing development environments must rebuild/install the connector with
``tools/cdeadmin_build_mariadb_driver.py`` or rerun the native environment setup;
an older wheel with only exact-temporal support is insufficient. The shared
build path applies the source patch on each native platform. Linux qualification
does not establish Windows/macOS acceptance.

``tools/cdeadmin_mysql_family_session_diagnostics_qualification.py --engine mariadb``
checks original-session unbound and bound ROW_COUNT, GET DIAGNOSTICS, error and
warning areas, failed-routine policy, explicit rollback, cancellation and unread
disconnects through the authenticated API. This scope does not establish that
every other catalog/editor/session operation preserves native diagnostic state.

Native backup stages and table backup locks
-------------------------------------------

The database context menu's Backup / Native MariaDB backup stages action opens
the operations workspace with native BACKUP STAGE START, FLUSH,
BLOCK_DDL, BLOCK_COMMIT and END, plus BACKUP LOCK database.table and BACKUP
UNLOCK. These are implemented by the acquired 12.2.2 community source in
``sql/backup.cc``. They require no closed source Enterprise component.

Review binds the original connection ID, server UID, authenticated/effective
principals, active role, SQL mode and transaction/autocommit flags. Both native
command families perform implicit commits (``CF_AUTO_COMMIT_TRANS`` in
``sql/sql_parse.cc``), so the workflow refuses an already active transaction
before review and again before dispatch. It never commits or rolls back pending
user work to admit a backup command. Lock waits use native SET STATEMENT scope
and the complete native integer range 0..31536000, restoring the session's
ordinary lock timeout after the command.

The existing MariaDB execution owner supplies background completion, native
diagnostics, bounded result delivery and cancellation through its independently
authenticated, server-verified KILL QUERY connection. Reviews expire and are
one-use. Repeated apply calls read the original receipt. A known acknowledgement
remains acknowledged when subsequent observation fails; an uncertain mutation
reply is not replayed. Native stage ordering and forward jumps are enforced by
the server rather than a fabricated application stage catalog.

Locks belong to the original native connection. END releases backup stages;
UNLOCK releases the table backup lock. BACKUP LOCK releases a previous table
backup lock before acquiring its replacement, including when that acquisition
fails. Cancelling or failing a transition does not promise release of earlier
stage locks. Explicit session close physically discards a connection used for
these commands, including pooled sessions configured without reset, so backup
locks cannot be inherited by a later pool borrower.

Receipts identify command acknowledgements and explicitly do not infer current
global lock ownership or successful physical backup files. They are scoped to
the live original session. Durable receipt retention, physical file-copy,
prepare/restore and recovery-chain orchestration remain separate acceptance
items. ``tools/cdeadmin_mariadb_backup_stages_qualification.py`` exercises both
normal/Oracle SQL modes, independent native DDL blocking, cancellation, native
RELOAD refusal, transaction preservation and pooled connection release on an
owned MariaDB fixture.
