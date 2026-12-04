# Outstanding work, ordered by ease

**Status: working list, 3 December 2026. Order proposed by Claude; not yet approved by the owner. Items 1 to 5 done on 3 December 2026.**

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day.*

**Purpose (owner, 3 December 2026):** analytics is paused until the DDN team is ready with the new work. In the meantime, do the easiest outstanding work first, in this order, until only the hardest is left or DDN is ready.

**How the ordering was made.** From `docs/ALPHA04_WORK_ORDER.md` (foundations F1 to F13, the waves), the "gaps found" lists in the screen documents, the "verify" rows in the specifications, and a quick look at the code for a few items. Ease means: how much of it is already decided, how self-contained it is, how little it needs a live system or another team, and how easy it is to prove it works. It is an estimate from the specifications and a quick look, **not a full code audit**; an item can move when its code is opened.

**Blocked, so not on the list:** everything in Analytics (paused); everything that waits on the DDN team (landscape, whiteboard, mind maps, the notations, the ERD's return, the screen mesh, the DDN behaviours in `docs/DESIGN_PLANNING.md` section 6); the ScratchBird connector (a moving target, `docs/SCRATCHBIRD_SUPPORT.md`).

## Tier 1: documents only (no code)

| # | Item | What it produces | Needs from the owner |
| --- | --- | --- | --- |
| 1 (**done**: `docs/SPEC_GAP_REGISTER.md`) | **One gap register.** Collect every "gap found" from the seven screen documents and the parity screens into one list with the proposed default for each | `docs/SPEC_GAP_REGISTER.md` | Nothing to start |
| 2 (**done**: `docs/OUTWARD_EFFECT_REGISTER.md`) | **Outward-effect switch register (F13).** Every feature that sends or listens, off by default: notifications, e-mail, commands, passive listener, endpoint, Git remotes, tracker writes, attachment sharing | One table, one owner module each | Nothing to start |
| 3 (**done**: `docs/PERMISSION_REGISTER.md`) | **Permission register (F11).** Every new permission named across the specifications, with a proposed name, who holds it by default and what it guards | One table | A review of the default roles |
| 4 (**done**: `docs/VERIFY_CHECKLIST.md`) | **"Verify" checklist (Wave 0).** Every row marked verify, with how to check it (a query, a test, a file to read) | One checklist | Nothing to start |
| 5 (**done**: `docs/UI_PATTERNS.md section 8a`) | **Status vocabulary.** The one list of status words and glyphs (UP, DOWN, UNREACHABLE, OK, WARNING, CRITICAL, UNKNOWN, STALE, FLAPPING, downtime, acknowledged, not checked, not reported) used by every module | A section in `docs/UI_PATTERNS.md` | Confirmation of the wording |
| 6 (**done** 3 December 2026: 83 of 84 gaps answered, see `docs/SPEC_GAP_REGISTER.md`) | **Small definitions with obvious defaults,** asked in batches of four as in the screen reviews: Project Manager (release, milestone, maintenance window, on-call rotation, starter statuses), Health Reporter ("unhandled", command permissions), Reporting (sign-off details, recipient fields), Data Developer (snapshot per engine, retention), Data & Engine Manager (registration fields per engine) | Specification rows | Your answers |

## Follow-ups created by the gap answers (design, no code)

* Draw the **contact groups** screen (HR-NAG-CFG-06, HR-D34), the one parity row without a screen.
* Add a **screen model for cubes** (hierarchies, KPI bands, perspectives, translations, allocation rule) to `docs/CUBES.md` and draw it in a later mockup round (DP-D25).
* The **whiteboard pen and sticky note** wait on the DDN team (GAP-DP-06, the one gap left open).

## Tier 2: small, self-contained code with tests

| # | Item | Why it is easy | Check |
| --- | --- | --- | --- |
| 7 (**done**: `status/statusVocabulary.js`, `StatusMark`) | **Shared status vocabulary as code** (item 5): one module of words, glyphs and rules used by tiles and screens | Constants and a lookup; no network | Unit tests; every screen's mapping |
| 8 (**done**: `endpoints/environment_tags.py`, route and node field; the registration form field waits for the form work) | **Environment tags on connections (F6):** the fixed set the user can extend, stored with the connection | The connection record already has an extension profile | Unit tests; the registration screen |
| 9 (**done**: `report_engine/`) | **Report writers: Markdown and HTML** (F5). DOCX and ODT are harder and come later | Text in, text out; no layout engine | Golden-file tests |
| 10 (**done**: `health_reporter/nagios_parse.py`, `nagios_resolve.py`) | **Nagios configuration parser** (clean-room, from the public description): read object definitions, templates and inheritance into the object model, report errors in plain language | A pure function over text; many samples can be written | Parser tests on sample configurations |
| 11 (**done**: `design_store/attachments.py`, schema version 5) | **Attachments backend** (`docs/ATTACHMENTS.md`): kinds, the 50 MB limit, the deny list, the blob table, the journal entries | A known table and rules; no UI needed to prove it | Unit and database tests |
| 12 (**part done**: read side, `mariadb/security.json`; the grant and revoke operations are the rest) | **MariaDB security descriptor** (DM-SEC-02): copy the MySQL one and adjust | The MySQL descriptor is complete and verified | Descriptor validator; **a live MariaDB to verify** (if none is available it is marked unverified) |

## Tier 3: medium, but with clear patterns

| # | Item | Notes |
| --- | --- | --- |
| 13 (**done**: `design_store/activity_journal.py`; the producers are not wired) | **Activity journal (F4)** | Per-user record of queries, changes and connections, no SQL text by default; many modules read it |
| 14 (**done for connections**) | **Recents and favourites** (Data & Engine Manager) | Favourites in the tree; recents feed the user dashboard |
| 15 (**done except what waits on other modules**: page, modes, tile contract, all twelve standard tiles, Customise, the attention feed, tray and notifications; the tiles whose sources are not built say so; see `docs/USER_DASHBOARD.md` section 10d) | **User dashboard frame:** the four modes, the tile contract, and the Session, Connections, Quick starts and My work tiles | Needs F2 for Connections |
| 16 (**done**: `connection_state/`; the Data Studio session layer reports opened, dropped, recovered and closed; other session owners (monitoring, collectors) do not yet) | **Connection state service and events (F2)** | Defined, connected, failed, by engine, with a change event; the first producer for the attention feed |
| 17 (**drafts done**: no draft operation is left on any engine; 15 operations are blocked on test environments listed in `docs/TEST_ENVIRONMENT_NEEDS.md`, to be built) | **Draft operations, the long tail:** SQLite 113 and PostgreSQL 40 | Each is small; the total is large; do them as a sequence of batches |
| 18 (**backend and API done**; the grid screen waits for the Project Manager module shell, Excel for a library decision; see `docs/PROJECT_MANAGER.md` section 15) | **Asset registry (F7):** types, grid, CSV import and export, history | A real feature; the grid component exists |
| 19 (**done as stamped, 4 December 2026**: no document is unreviewed; 131 were checked against the code, 97 by a program only, and **56 are reviewed but unverified or out of date** and need a person with the running application, listed in `docs/DOCUMENTATION_STATUS.md`; tools `doc_check.py`, `doc_labels.py`; findings 93 to 95) | **Documentation review, the 351 unreviewed documents** | Mechanical per document but large; start with user-facing ones. `docs/DOCUMENTATION_STATUS.md` shows what remains |

## Tier 4: hard, left for last

Attention feed and the tray (F1); the check engine and state engine (F8); the Health Reporter plugin runner and scheduler; Data Developer engine adapters (F10) and compare and deploy; change capture (CDC); ETL; the report designer and DOCX/ODT writers; the cube explorer, endpoint and importers; the Windows and macOS engines; the Organisation tile and the master; the locale pipeline (F12) in every wave.

## How to work through it

Take the items in order. Each one ends with a check that shows it works (a test, a generated file or a document the owner reads), and a commit. Items in Tier 1 that need an answer are asked in batches of four, as in the screen reviews. Move an item to a lower tier if opening it shows it is harder than estimated, and say so.

**Done outside the numbered list (4 December 2026):** the user dashboard's decision logic moved from JavaScript to the host (`docs/USER_DASHBOARD.md` section 10d; `docs/ENGINEERING_CONSTRAINTS.md` EC-3).
