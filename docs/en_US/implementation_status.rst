.. _implementation_status:

*********************
Implementation status
*********************

*Documentation last reviewed: 1 January 2027, for Alpha 0.4 (in preparation, not yet released).*

The state of the project is published in one place, `the status report
<https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/>`_. A program
makes it from the source code, the audit records and the test results, so it does not
grow old as a page written by hand does. Until 1 January 2027 this page held such
figures; they are in the Git history.

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Question
     - Where to look
   * - How far is each module?
     - `Status report <https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/>`_
   * - How far is each of the six databases?
     - `Engine by engine <https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/data-engine-manager.html#engines>`_
   * - How far are the other databases?
     - `Other database engines <https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/other-engines.html>`_
   * - What is known to be wrong?
     - ``docs/ALPHA400_FINDINGS.md``
   * - What must be true before a release?
     - `The release gate <https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/release-gate.html>`_ and ``docs/RELEASE_GATE.md``
   * - How is the report made?
     - ``docs/STATUS_REPORT.md``

What does not change from report to report
==========================================

* Nothing is approved for release, and no version is for production use.
* Alpha 0.4 is for six databases: PostgreSQL, MySQL, MariaDB, Firebird (server and
  embedded), SQLite and DuckDB. The others follow one at a time, each when it meets
  what the first six have to meet.
* Support for the ScratchBird Engine is not part of Alpha 0.4.
* There are no installers. Studio is built from its source code.
* The program needs Python 3.14 or newer (:doc:`python_runtime_policy`).

Technical detail
================

* :doc:`six_engine_completion`: what each of the six databases needs.
* :doc:`mysql_functional_completion`, :doc:`firebird_catalog_completeness`,
  :doc:`firebird_dashboard_collectors` and :doc:`firebird_desktop_lifecycle`.
* :doc:`ddn_database_roundtrip`: how diagrams and databases exchange designs.
* :doc:`implementation_status_history`: notes of October and November 2026.
