Firebird driver development and platform handoff
===============================================

*Documentation last reviewed: 17 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked against the pins and tooling that day: the engine version equals `tools/reference_engine_demos/engine_versions.json`; the driver pin equals `requirements.txt`, `tools/reference_engine_demos/requirements.txt` and the installed package; every script path named exists. The version-policy paragraph below was checked against `sdk/version_policy.py`, the capabilities file and live runs on Firebird 3.0.14, 4.0.7 and 5.0.4 containers (Linux only). The functional checklists, receipts, platform steps and behaviour described elsewhere were not all re-run.*

ScratchBird Studio's Firebird provider targets Firebird 5.0.4 (the reference and only
*qualified* version) and currently pins ``firebird-driver==1.10.11``.

Version policy (owner direction 2026-12-11, ``sdk/version_policy.py``): a server
is admitted when the Firebird project still supports its series. The stable
series 3.0, 4.0 and 5.0 are admitted; 2.5 (discontinued 24 June 2019) and 6.0
(alpha, not a stable series) are refused. The capabilities file
(``ui_descriptors/firebird/capabilities.json``) declares ``version_range``
minimum 3.0.0 and tested ``["5.0.4"]``. Every admitted version other than 5.0.4
is reported as ``untested_in_range``: it may connect, be listed and use the
features whose own version gates pass, but it has no qualification of its own.
Evidence on 2026-12-17: ``tools/tests/test_older_versions_live.py`` started
``firebirdsql/firebird:3`` (3.0.14) and ``:4`` (4.0.7) containers, admitted both,
listed their catalog (server, database, table, view, column, index, constraint,
server-status; publications only from 4.0) through the 5.0.4 client library, and
passed. That is admission and catalog listing, not a feature qualification; the
other test files and qualification scripts run against 5.0.4 only, except the
ODS migration tests, which build Firebird 3 and 4 databases as upgrade inputs. Both authenticated network attachments and local
embedded attachments use the native Firebird client API. The backend team owns
driver correctness, engine-specific operations, capability reporting and
functional forms. Windows and macOS teams own native UX refinement and platform
QA; low-level defects found there return to the backend workstream.

Dependencies and library selection
----------------------------------

Install the application, regression and reference-engine Python requirements in
one platform-native virtual environment. Keep the repository lockfiles and
driver pin. The previous Linux native receipt used Python 3.12; it is historical
under the current Python 3.14 minimum. Requalify the Firebird client and
embedded modes on Python 3.14. Do not copy a Linux virtual
environment or native library into Windows/macOS.

Use a complete Firebird 5.0.4 distribution of the same architecture as Python:

* Windows: ``fbclient.dll`` with its dependent runtime libraries and plugins.
* macOS: the distribution's native client dylib/framework, matching the Python
  process architecture, with its plugin and internationalisation resources.
* Linux: ``libfbclient.so`` and the matching distribution resources.

Set ``CDEADMIN_FIREBIRD_CLIENT_LIBRARY`` to the absolute client-library path
before starting the application. Library selection is process-wide: restart
before changing it. The provider refuses changing an already initialized API
to another library. For embedded execution, the complete local engine, plugins,
ICU/internationalisation files and writable database/lock locations are required;
a client library alone is insufficient. Select the owned runtime root through
``FIREBIRD`` when the runtime is not installed in its standard location. Native
loader diagnostics, OS permissions, quarantine/signing and architecture issues
must be tested on their actual host; Linux evidence does not establish them.

Running the Firebird test suite
-------------------------------

The Firebird pytest files create real embedded databases and need the same
runtime selection as the application. On Linux the reference runtime installs
itself: ``python tools/development/firebird_runtime.py`` extracts Firebird 5.0.4
from the official image into ``.devstate/firebird-runtime/5.0.4`` (ignored by
Git), checks its pinned client-library hash and proves it with an embedded
database; ``eval "$(python tools/development/firebird_runtime.py --env)"``
exports the variables below. Docker is needed once, for the extraction.
Windows and macOS use the vendor distribution instead. Run the tests from the
repository root with
``FIREBIRD``, ``LD_LIBRARY_PATH`` (``DYLD_LIBRARY_PATH`` on macOS, ``PATH`` on
Windows) and ``CDEADMIN_FIREBIRD_CLIENT_LIBRARY`` selecting one complete
Firebird 5.0.4 runtime::

    R=/path/to/firebird-5.0.4
    export FIREBIRD=$R LD_LIBRARY_PATH=$R/lib \
        CDEADMIN_FIREBIRD_CLIENT_LIBRARY=$R/lib/libfbclient.so.5.0.4
    python -m pytest tools/tests/test_firebird*.py \
        tools/tests/test_ui_descriptor_security_firebird_live.py

Without them the embedded attachment fails (status code 335544375), and a full
run reports well over a hundred failures and errors across the embedded
boundary, route isolation, query limit, failed-query cleanup, limbo, external
data source pool and service-user files. Those are environment failures, not
product defects. With a complete runtime the Firebird files pass (11,364 passed,
1 skipped on Linux x86-64, 2026-11-28). Do not read failures from a run made
without the runtime selected as evidence about the provider.

Portable native driver gate
---------------------------

``tools/cdeadmin_firebird_driver_platform_gate.py`` uses an installed runtime or
an already running dedicated test server. It does not depend on Docker, Linux
runtime staging or browser automation. Run it from the repository root in a
fresh process. Select an existing dedicated fixture directory that the server
(or embedded process) can write. The runner generates a random database name,
never overwrites a database, and drops only the database it successfully created.
No existing database belongs in the route file.

For a network test, create a UTF-8 JSON route file such as::

    {
      "host": "127.0.0.1",
      "port": 3050,
      "user": "PLATFORM_TEST_USER",
      "auth_plugin_list": "Srp256",
      "wire_crypt": "Required"
    }

The test principal needs database creation rights and access to the chosen test
directory. Passwords are prompted without echo. For automation, use
``--password-env NAME`` to name a process environment variable; never place a
password in a command or route file. The runner also checks Services API
attachment and engine version. It changes no server configuration or accounts.

Windows example, with a native Windows server directory::

    python -B -m tools.cdeadmin_firebird_driver_platform_gate --route-json C:\qa\route.json --fixture-directory C:\qa\databases --server-path-style windows --client-library "C:\Program Files\Firebird\Firebird_5_0\fbclient.dll" --evidence C:\qa\evidence\driver-001 --exhaustive-codecs

macOS example; replace the client path with the installed distribution path::

    python3 -B -m tools.cdeadmin_firebird_driver_platform_gate --route-json /Users/developer/qa/route.json --fixture-directory /Users/developer/qa/databases --server-path-style posix --client-library /absolute/path/to/libfbclient.dylib --evidence /Users/developer/qa/evidence/driver-001 --exhaustive-codecs

For a remote server, the fixture directory and ``--server-path-style`` describe
the server filesystem, not the workstation filesystem. The evidence directory
is always local to the runner and must not already exist.

For embedded mode, use this route instead::

    {"attachment_mode": "embedded", "user": "PLATFORM_LOCAL"}

Choose a dedicated local fixture directory and the local server path style.
Do not supply host, port, network authentication options or a password. This
mode creates its own database and exercises a second local attachment; it does
not attempt a Services API connection.

The basic gate exercises production provider creation/opening, non-ASCII
metadata and values, integer ARRAYs, a large text BLOB, pending/committed
visibility through an independent attachment, explicit rollback/commit,
bounded BLOB streaming, Services API attachment where applicable, handle
release and owned-database cleanup. ``--exhaustive-codecs`` additionally checks
all 47 legacy charsets, the complete GB18030 Unicode-scalar and admitted
one/two/four-byte grammar domains, and canonical UNICODE_FSS conversion for
every Unicode scalar against native conversions. Allow several
minutes for that mode; run it on each new Python/native-runtime combination.

The receipt records actual platform, architecture, Python/driver/client
versions, selected-library hash, provider source hashes, completed checks and
cleanup. Exceptions are recorded by type without raw native messages or
credentials. A failed check or incomplete cleanup returns a nonzero exit status.
The random fixture name remains in the receipt for investigating an interrupted
creation or cleanup; the runner never guesses that an uncertain creation may
safely be deleted.

UNICODE_FSS compatibility limit
-------------------------------

The provider distinguishes FSS SQL/identifier encoding from UTF8 data-message
and ARRAY transport. This prevents silent supplementary-character narrowing.
The qualified native 5.0.4 runtime still rejects some supplementary inputs on
FSS attachments and can corrupt its default FSS text-BLOB conversion. Those
paths fail explicitly: ordinary reads reject invalid UTF8 and streaming reads
validate text incrementally before declaring completion. No bytes are stripped
and no SQL is replayed. Use a UTF8 attachment for unrestricted Unicode SQL,
input and text BLOBs. BMP FSS BLOBs, exact scalar reads and character ARRAY reads
are qualified separately. These engine limits are not Windows/macOS UX issues.

Network administration task qualification
----------------------------------------

``tools/cdeadmin_firebird_network_tasks_gate.py`` runs the generic provider
checks and the specialized native object gates together. It covers every task
declared by the exact Firebird 5.0.4 network dialect contract, including global
and local mappings, storage, shadows, external functions, BLOB filters, native
object replacement, role membership, privileges, view writes and column order.
Use the supported Python 3.14 runtime and pinned driver 1.10.11:

.. code-block:: bash

   PYTHONPATH=tools:web:. LD_LIBRARY_PATH=/path/to/firebird/lib \
     python tools/cdeadmin_firebird_network_tasks_gate.py \
       --runtime-root /path/to/firebird \
       --source-root /path/to/firebird-source \
       --ddn-work /path/to/external/ddn-intake \
       --evidence-root /path/to/external/new-evidence

The exact Firebird Docker image must be available for the container gates.
Each gate owns its server, databases, files and security changes. The runner
refreshes DDN before each gate and records receipt hashes and source bindings.
It collects all gate results and returns failure for missing tasks, failed
gates, source changes or a changed DDN snapshot. Only explicit successful native
task receipts contribute coverage. The generic verifier's partial task list
alone cannot close the network dialect. Form validation and whole-product
acceptance remain separate responsibilities.

Additional qualification responsibilities
-----------------------------------------

A portable-gate pass is a driver integration result, not full product acceptance.
Use the retained native qualification gates for the affected area when reporting
a defect or qualifying a change:

* ARRAYs: ``cdeadmin_firebird_array_charset_gate`` covers every catalog charset
  with fixed/varying arrays, ordinary and streamed reads, views and scalar
  subscript comparisons. Its local runtime fixture is currently Linux-specific.
* Character conversions: the legacy and GB18030 oracle callbacks are also
  invoked by the portable gate, so platform teams need not port Linux staging.
* Authentication and network options: repeat actual native plugin negotiation,
  encryption, connection interruption and credential lifecycle checks.
* Windows-specific: Win_Sspi requires a Windows application host; XNET requires
  actual local shared-memory transport. Neither is established by password/TCP
  tests or by a Windows browser connected to a Linux application.
* Embedded runtime: verify DLL/dylib and plugin discovery, concurrent attachment,
  file permissions/ACLs, lock cleanup and recovery on the native OS.
* Native forms and application lifecycle: verify functional operations through
  the platform application, then perform keyboard, accessibility and visual QA.

Keep evidence outside the repository. Report the exact source revision and
uncommitted source hashes, architecture, driver/native-library versions,
redacted reproduction and receipt. A successful Linux test must not be recorded
as Windows/macOS acceptance. UI and packaging acceptance are independent of
backend feature coverage; unresolved backend defects remain explicit work.


Catalog inventory qualification
===============================

Use ``tools/cdeadmin_firebird_catalog_completeness_gate.py`` to reconcile raw
native catalog identities against provider resources and actual navigator
reachability. It includes restricted network and embedded captures, account
attribute and plugin-binding checks, and the named catalog/driver-information
failure-injection gate. See :doc:`firebird_catalog_completeness`. Catalog identities
include authentication plugins for users and package scope for routine members;
consumers must preserve the returned opaque resource IDs when navigating or
performing operations. Existing cached user IDs require a catalog refresh.

Platform and release evidence pipeline
======================================

The portable driver gate now constructs the embedded provider for embedded
routes and records native transport/authentication observations. The broader
``firebird-platform`` stage adds exhaustive conversions, the completed backend
workflow inventory, Windows XNET/Win_Sspi fixtures and content-bound release
aggregation. See :doc:`firebird_platform_release` for execution and scope.
