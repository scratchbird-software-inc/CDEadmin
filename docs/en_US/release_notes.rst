*************
Release Notes
*************

*Documentation last reviewed: 1 January 2027 (the list for Alpha 0.4); 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked that day: the version string ``0.4-alpha`` is the product version (``web/version.py``), the six supported databases and "the other 18" match the README and the implementation status page, and the ERD import claim was corrected to match finding 89 of ``docs/ALPHA400_FINDINGS.md``. The "earlier history" below is retained pgAdmin release history and is not reviewed.*


Alpha 0.4 (December 2026)
=========================

Alpha 0.4 is in preparation and has not been released. When it is, it will be
the first build released for everyone to try. It is an alpha: it is for people
to play with, review and give feedback on, it promises nothing, and it is not
for production use. The program reports its version as ``0.4-alpha`` and shows
the date and time of the build on the sign-in page and in Help, About.

* Six databases are supported: PostgreSQL, MySQL, MariaDB, Firebird (server and
  embedded), SQLite and DuckDB. The other 18 follow one at a time, each when it
  meets the same tests and requirements. See :doc:`implementation_status`.
* New in this build: the ERD designer can import the live catalog of the six
  databases (run through the interface for PostgreSQL and SQLite only; the readers for
  the other four have tests but have not been run through the interface); the interface scales itself to smaller windows; the Analytics
  module (jobs, data sources, displays, dashboards) is one module; many labels
  and messages were rewritten in plain language; raw JSON text boxes were
  replaced by typed editors; known problems are listed in
  ``docs/ALPHA400_FINDINGS.md``.
* The program has a new name: ScratchRobin became ScratchBird Studio on 31 December
  2026. Its diagrams use ScratchBird Notation (files ending in ``.sbnd``, ``.sbna`` and
  ``.sbnn``), formerly DDN. Older designs still open.
* Studio draws its diagrams itself, on the host, and sends them to the window in tiles,
  so that large diagrams can be shown.
* A status report made from the code and its tests replaces the hand-written progress
  pages.
* Not done: installers, signing, Windows and macOS qualification, and release
  approval.

Earlier history
===============

The entries below are the retained historical pgAdmin release notes through the
9.17 source baseline. They document provenance and inherited PostgreSQL-provider
behavior; they are not ScratchBird Studio release notes and do not describe the
current multi-engine implementation.

.. toctree::
   :maxdepth: 1


   release_notes_9_17
   release_notes_9_16
   release_notes_9_15
   release_notes_9_14
   release_notes_9_13
   release_notes_9_12
   release_notes_9_11
   release_notes_9_10
   release_notes_9_9
   release_notes_9_8
   release_notes_9_7
   release_notes_9_6
   release_notes_9_5
   release_notes_9_4
   release_notes_9_3
   release_notes_9_2
   release_notes_9_1
   release_notes_9_0
   release_notes_8_14
   release_notes_8_13
   release_notes_8_12
   release_notes_8_11
   release_notes_8_10
   release_notes_8_9
   release_notes_8_8
   release_notes_8_7
   release_notes_8_6
   release_notes_8_5
   release_notes_8_4
   release_notes_8_3
   release_notes_8_2
   release_notes_8_1
   release_notes_8_0
   release_notes_7_8
   release_notes_7_7
   release_notes_7_6
   release_notes_7_5
   release_notes_7_4
   release_notes_7_3
   release_notes_7_2
   release_notes_7_1
   release_notes_7_0
   release_notes_6_21
   release_notes_6_20
   release_notes_6_19
   release_notes_6_18
   release_notes_6_17
   release_notes_6_16
   release_notes_6_15
   release_notes_6_14
   release_notes_6_13
   release_notes_6_12
   release_notes_6_11
   release_notes_6_10
   release_notes_6_9
   release_notes_6_8
   release_notes_6_7
   release_notes_6_6
   release_notes_6_5
   release_notes_6_4
   release_notes_6_3
   release_notes_6_2
   release_notes_6_1
   release_notes_6_0
   release_notes_5_7
   release_notes_5_6
   release_notes_5_5
   release_notes_5_4
   release_notes_5_3
   release_notes_5_2
   release_notes_5_1
   release_notes_5_0
   release_notes_4_30
   release_notes_4_29
   release_notes_4_28
   release_notes_4_27
   release_notes_4_26
   release_notes_4_25
   release_notes_4_24
   release_notes_4_23
   release_notes_4_22
   release_notes_4_21
   release_notes_4_20
   release_notes_4_19
   release_notes_4_18
   release_notes_4_17
   release_notes_4_16
   release_notes_4_15
   release_notes_4_14
   release_notes_4_13
   release_notes_4_12
   release_notes_4_11
   release_notes_4_10
   release_notes_4_9
   release_notes_4_8
   release_notes_4_7
   release_notes_4_6
   release_notes_4_5
   release_notes_4_4
   release_notes_4_3
   release_notes_4_2
   release_notes_4_1
   release_notes_4_0
   release_notes_3_6
   release_notes_3_5
   release_notes_3_4
   release_notes_3_3
   release_notes_3_2
   release_notes_3_1
   release_notes_3_0
   release_notes_2_1
   release_notes_2_0
   release_notes_1_6
   release_notes_1_5
   release_notes_1_4
   release_notes_1_3
   release_notes_1_2
   release_notes_1_1
   release_notes_1_0
