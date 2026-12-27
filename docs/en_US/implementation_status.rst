.. _implementation_status:

*********************
Implementation status
*********************

*Documentation last reviewed: 3 December 2026, for Alpha 0.4. Alpha 0.4 is in
preparation and is not released; this page describes the development build as it
stood on that date.*

Short version
=============

* **Alpha 0.4 will be an alpha** (in-house it is called "the 400 release"). It
  is for people to try, review and give feedback on. It promises nothing and is
  **not ready for production use**. Nothing on this page is a release approval.
* **Six databases are supported for Alpha 0.4:** PostgreSQL, MySQL, MariaDB,
  Firebird (server and embedded), SQLite and DuckDB. They are the six that
  reached the level of testing we demand, which is why they ship first.
* **The other 18 follow one at a time.** Each is released when it passes the
  same tests and meets the same requirements as the first six. We are starting
  with open-source databases and plan commercial ones during the beta period.
* **The release gate is still ahead.** The Analytics module is being finished
  now. The other modules are returned to afterwards and finished before the
  Alpha 0.4 release gate (see `State of the modules`_).
* The program now reports version ``0.4-alpha`` ("Alpha 0.4"). The sign-in page
  shows the date and time the build was made under it, and so does Help, About.

State of the modules
====================

As of 3 December 2026. The module list comes from ``docs/MODULE_MAP.md``.

.. list-table::
   :header-rows: 1
   :widths: 24 76

   * - Module
     - State
   * - **Analytics**
     - **Being finished now.** Built: jobs, data sources (live, cached, local),
       displays, dashboards, library and sharing, alerts, e-mailed reports,
       embeds, dashboard server and AI drafting (all switched off by default).
       Still to do: the Monitor and settings screens, the cube explorer and cube
       data source, and retiring the older BI screens after the owner accepts the
       conversion report (``docs/ANALYTICS_CONVERSION_REPORT.md``).
   * - Data & Engine Manager
     - The Data Navigator and SQL Editor work for the six supported databases
       today. To be finished before the gate. *Update, 19 December 2026:* the
       automated test suites for all six databases ran against live servers
       (PostgreSQL 1,913 passed; MySQL 2,842 passed, 3 skipped; MariaDB 565
       passed, 1 failed on a mismatched proof checksum (fixed afterwards), 1 skipped; Firebird 11,656
       passed in one process after 7 failures were fixed the same day; SQLite 1,370 passed, 48
       skipped; DuckDB 1,065 passed on 1.5.2 and 1,064 passed, 1 skipped on
       2.0.1). This is test evidence, not a click-through of every screen.
       Still open before the gate: PostgreSQL still opens the inherited tree
       by default (gates G-5 to G-7 in :doc:`ui_standard`), the SQL Editor
       parity checks (G-3), vendor-tool replacements and the live
       qualification scripts listed on each engine's page.
   * - Design & Planning
     - Includes the ERD designer. The ERD gets **surface fixes only** for now;
       it will be tested against every supported database when we return to it.
   * - Data Developer
     - Schema comparison, screen mesh designer, import and export, CDC and
       replication exist in part. To be finished before the gate.
   * - Reporting
     - Built through specification phases 1 to 6 (store, template designer, generation, PDF, DOCX, ODT, XLSX, CSV, Markdown and HTML
       writers, report editor, sign-off, e-mail sending, schedules and five standard templates; 153 tests, last checked 27 December
       2026). Not yet shown in a browser and not opened in Word. DOCX and ODT were opened in LibreOffice 26.8 on 27 December 2026,
       which found and fixed missing ODT table styles. The incident and availability templates show a gap until Project Manager
       incidents and Health Reporter exist. The specification is still a draft awaiting the owner's approval.
   * - Project Manager, Health Reporter
     - Planned. Project Manager has an assets store and screens; Health Reporter has an engine core with no screens yet. Neither is
       complete.

How to read the status words
============================

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Word
     - What it means
   * - **Supported**
     - One of the six databases above. It has reached the level we are aiming
       for. In an alpha this still does not mean you can depend on it.
   * - **Provider baseline**
     - The database has a connector with its exact driver and capabilities, but
       not the full management features. It is *not* part of the supported set.
   * - **Local evidence**
     - A named test or live run passed against a stated source revision and
       database version. Evidence for one revision is not assumed for a later
       one.
   * - **Release-approved**
     - Would also need platform, legal, security, packaging and interface
       review. **Nothing is release-approved.**

The six supported databases
===========================

Figures come from the October to December 2026 checks described under
`What has been checked`_. They describe Linux runs against the exact database
versions named there.

.. list-table::
   :header-rows: 1
   :widths: 16 46 38

   * - Database
     - What works today
     - Still open
   * - **PostgreSQL**
     - Browse, edit, design and administer through the new object tree, with
       editors for the object kinds PostgreSQL has (tables, views, routines,
       roles, publications and so on), maintenance, backup and restore openers,
       dashboard, and the inherited tools. The move to the new tree finished on
       11 November 2026. Live test on PostgreSQL 18.3 passed. Supports the
       versions the PostgreSQL project itself supports.
     - Repeat the exact-version live runs for each workflow; live check of a
       registration that uses the new tree by choice.
   * - **MySQL**
     - Administration, monitoring, SQL history, diagram and data exchange.
       All 105 declared administration tasks have passing receipts. Catalog
       reconciled across 30 native categories.
     - End-to-end and browser review on each exact version; history in
       ScratchBird; current Windows and macOS runs.
   * - **MariaDB**
     - Its own catalog, history, monitoring and diagram workflows (it is not
       treated as MySQL). 129 declared tasks; the consolidated live gate on 18 December 2026 qualifies all 129
       (``complete: true``).
     - The same end-to-end and browser review; vendor-tool replacements.
   * - **Firebird** (server and embedded)
     - All 128 declared server administration tasks pass through 24 native
       checks. Embedded Firebird has its own profile and passed its attachment
       and recovery checks. Catalog completeness is compared against the
       native catalog for 25 categories. Dashboards, diagram exchange,
       Docker set-up and registration clone and move exist.
     - The wider Firebird checklist, browser and platform review, and history
       in ScratchBird.
   * - **SQLite**
     - Native file catalog, editor, monitoring and diagram work. All 32
       declared tasks pass on SQLite 3.53.0. Works from SQLite 3.35.0 upward
       with each newer feature switched on only where the version has it.
     - Manual interface and platform review.
   * - **DuckDB**
     - Registered-file catalog, administration and diagram work. All 35
       declared tasks pass on DuckDB 1.5.2.
     - Manual interface, file-mode and platform review.

The **ERD "Live Database Catalog" import** has readers for all six databases.
It has been run live through the interface for PostgreSQL and SQLite only. The
MySQL, MariaDB, DuckDB and Firebird readers have passing tests, and the full
test against every engine waits until we return to the ERD designer.

The other 18 databases
======================

Each has a connector with a **provider baseline** only. They are listed in the
program so you can see where support is heading; they are not supported yet.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Group
     - Databases (each released in turn, to the same standard)
   * - More everyday SQL
     - ClickHouse, Dolt, XTDB
   * - Scale-out SQL
     - CockroachDB, TiDB, Vitess, YugabyteDB (its SQL and its Cassandra-style
       interface are two separate connectors)
   * - Fast stores and ledgers
     - Redis, Apache Cassandra, FoundationDB, TiKV, Apache Ignite, immudb
   * - Documents, graphs, search, vectors, time series
     - MongoDB, Neo4j, OpenSearch (native and SQL/PPL are two connectors),
       Milvus, InfluxDB

Counted in full, the program has **24 connector groups** and **27 connectors**:
the six supported databases account for 6 groups and 7 connectors (Firebird
server and embedded are separate), the rest for 18 groups and 20 connectors.

What has been checked
=====================

* **Tests.** The Python and JavaScript test suites pass for the areas above,
  apart from the known problems listed in ``docs/ALPHA400_FINDINGS.md`` in
  the repository. The October consolidation passed 1,496 selected
  Python tests and 486 JavaScript tests; the interface suite has since grown
  to about 5,900 tests, of which all pass except a few that fail only under
  heavy load, and one that reads a scratch file that is not in the repository.
* **Live runs.** Seeded PostgreSQL 18.3, Firebird 5.0.4, MySQL 9.7.0, MariaDB
  12.2.2, SQLite 3.53.0 and DuckDB 1.5.2 each passed the eight-category provider
  check, with the object tree reaching every visible object (for example 2,443
  Firebird, 1,013 DuckDB and 90 SQLite). These are bounded Linux checks, not a
  full comparison against each database's own inventory.
* **Python.** The program needs Python 3.14 or newer
  (:doc:`python_runtime_policy`).
* **Screenshots and walk-through.** The wiki tour and website use screenshots
  taken from the running demo on 3 December 2026.
* **Build servers.** At the last check (14 October) the automatic builds on
  GitHub ended in a start-up failure that was not an application test result.
  This has not been re-checked for this page, so **no revision is called
  build-server-qualified.**

What is not finished
====================

* **Known problems** are kept in a living list, ``docs/ALPHA400_FINDINGS.md`` in the repository.
  Please add to it.
* **Windows and macOS.** Evidence so far is from Linux. Those platforms need
  their own runs before a cross-platform claim.
* **Interface review.** Form layout is reviewed by people; accessible-state and
  large-result behaviour reviews are still to do.
* **ScratchBird history.** Saving monitoring and SQL history in ScratchBird is
  wired up but its testing is on hold while ScratchBird is under heavy
  development.
* **Release work.** Installers, signing, updates, and the legal, security and
  release approvals are not done. There are no installers yet; build from
  source.
* **Full completion** of catalog, grammar checking, native recovery and diagram
  coverage is tracked per database in :doc:`six_engine_completion`. No database
  is claimed complete.

Where the detail is
===================

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Document
     - What it covers
   * - :doc:`six_engine_completion`
     - The full-product list for the six databases and what each still needs.
   * - :doc:`mysql_functional_completion`
     - MySQL (and the MariaDB hand-off) contracts and open items.
   * - :doc:`firebird_catalog_completeness`
     - How Firebird's catalog is compared with the native one.
   * - :doc:`firebird_dashboard_collectors`
     - Firebird dashboards and the collectors behind them.
   * - :doc:`firebird_desktop_lifecycle`
     - Firebird Docker set-up, registration clone and move, recreate, events.
   * - :doc:`ddn_database_roundtrip`
     - How diagrams and databases exchange design information.
   * - :doc:`python_runtime_policy`
     - Python versions the program supports.
   * - :doc:`implementation_status_history`
     - The detailed October and November 2026 notes this page replaces.
