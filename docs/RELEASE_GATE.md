# Releases and their gates

*Documentation last reviewed: 1 January 2027. Section 1 is decided. Section 3 is approved. Sections 4 to 7 are proposals that wait for the owner.*

A release goes out when it passes its gate: a list of conditions. The conditions for Alpha 0.4, and how far each one is, are on [the release gate page](https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/release-gate.html) of the status report.

## 1. Decided (owner, 1 January 2027)

| Release | Meaning | It ends when |
| --- | --- | --- |
| Alpha | Partly built. A chosen part of each module works. | Every module is built, and all 25 databases are fully supported. |
| Beta | Every module is built, and all 25 databases are fully supported. It is in quality assurance, and faults are repaired. | Quality assurance passes. |
| Gold | Quality assurance has passed. | |

* **Alpha 0.4 is the first official build,** with installers for the three systems. Nobody has to build it. It is the fourth release: 0.1, 0.2 and 0.3 were given privately to a few people.
* **Alpha 0.4 has to pass gate 1 only:** look and ask (section 3). The later gates belong to the alpha releases after it.
* **The alpha as a whole holds a part of each module.** The status report is the detailed list of tasks, and is updated as work is done.
* **Tests are gates:** speed, memory leaks and others of that kind.
* **Security is repaired in stages.**
* **Checking the languages is part of quality assurance,** so it belongs to the beta.
* **There are several alpha gates,** each about certain tasks. There are several beta gates too, and what quality assurance finds decides the ones after the first.
* **The alpha is for one person on one computer.**
* **It is for Linux, macOS and Windows,** built and tested with GitHub's own tools.
* **What is not ready is hidden.**
* **The open-source database engines belong to the alpha.** Only the commercial ones wait for the beta, as add-ons, once the first 24 are solid.
* **The beta begins only when all the modules are built and all 25 databases are fully supported: the 24 open-source ones and the ScratchBird Engine.** So the beta also waits until the ScratchBird Engine is ready.
* **Signing the installers comes later.**
* **Gold stays as it is,** apart from repairs, until the next planned release.

## 2. Where it is kept

* `tools/status_report/release_gate.json` holds the release stages and the conditions in plain words, with their state, what is known now, who acts, and the files that show it. Counts are not typed there. The report makes them.
* Conditions 1 to 15 keep the numbers of section 7 of `docs/ALPHA04_WORK_ORDER.md`. The owner added 16 to 19 on 1 January 2027 (section 8).
* Only the owner changes what a condition requires. A state goes to `met` only with evidence that another person can look at.

## 3. The alpha gates (approved 1 January 2027)

Each gate is a set of tasks that a person can do from start to end. A gate passes when its areas work, the tests of section 4 pass for them, and everything outside it is hidden. Inside an area, single controls can still be moved to a later gate.

| Gate | What a person can do | Areas |
| --- | --- | --- |
| 1. Look and ask | Connect to one of the six databases, look around, edit a row, write SQL. Install, start and remove the program. | **Data & Engine Manager:** Connections, Data viewer, SQL editor, Inspector and search<br>**User Dashboard:** Dashboard, Colours, fonts and layout, Menus, icon bars and actions, Preferences and access, Window, search and help, Sign-in and accounts |
| 2. Change and protect | Make and change tables, grant rights, import, export, back up and restore, see how a server is doing. | **Data & Engine Manager:** Object editor, Security, Import and export, Backup and restore, Dashboard, Debugger<br>**User Dashboard:** Background jobs and files |
| 3. Design and move | Draw a database, compare two, prepare a change, copy data, keep scripts in Git. | **Design & Planning:** Model designer, Compare and change plan, Data dictionary, Cube designer<br>**Data Developer:** Source control, Compare, Migrations, Move data, Test data<br>**Notation tools:** Viewer, Designer, Converter |
| 4. Answer | Turn data into charts, dashboards and reports. | **Analytics:** Library, Job workspace, Query builder, Display editor, Dashboard designer, Dashboard viewer<br>**Reporting:** Report editor, Template designer, Library |
| 5. Work and watch | Keep what belongs to a piece of work together, and watch systems. | **Project Manager:** Project Explorer, Assets, Import assets, Plan<br>**Health Reporter:** Status, Configure |

The remaining areas, the other eighteen open-source databases and the ScratchBird Engine are for later alpha gates, because the beta begins only when all of them are done. **Data & Engine Manager:** Server administration, Engine tools, Version currency, Environments, Data quality, Command line, Discovery, ML and vector, Engine panels; **Project Manager:** Work items, Rotations and escalation, Schedules, Database state, Sharing, People and teams, Incident, Incident report, Runbook, Systems checks, Handover log, Notebooks; **Analytics:** Models, Monitor; **Design & Planning:** Diagram, Landscape, Whiteboard, Mind map, Document, Screen mesh designer; **Reporting:** Send, Schedules; **Data Developer:** Deploy, Pipelines, Streaming, Environments, Lineage, Data contracts, API designer; **Health Reporter:** Status map, Control, Reports, Engine, Import and export, Containment hierarchy, Tracing; **User Dashboard:** Customise, AI assistant, AI administration; **Notation tools:** Verifier.

`tools/status_report/alpha_gates.json` says which areas belong to each gate. The status report shows every gate as its own list of tasks, with its own percentage, and the page of each area names its gate.

## 4. Proposed: the tests

Each test is a program in the repository that gives a figure, compares it with a limit and keeps the result for the report. Measure first, then set the limit, then hold every later build to it.

| Test | What it measures | For |
| --- | --- | --- |
| Speed | Starting, opening a connection, listing 10,000 tables, showing and scrolling a million rows, typing in the SQL editor, drawing a large diagram | Alpha |
| Memory leaks | The same work repeated hundreds of times, in the host program and in the window: open and close tabs, run queries, connect and disconnect | Alpha |
| Things left open | Database sessions, files, processes and temporary folders still there after everything is closed | Alpha |
| Large and awkward data | Very wide tables, very long texts, empty results, all data types of each database | Alpha |
| Broken connections | The server stops, the network drops or the disk is full in the middle of a change. Studio never says that something succeeded when it did not | Alpha |
| Installing | A clean computer: install, start, connect to each of the six, upgrade, remove | Alpha |
| Long run | One day for the alpha, seven days for Gold | Alpha, Gold |
| Many people at once | Several people on one server installation | Beta |
| Use without a mouse or with a screen reader | Every screen in the release | Beta |
| Languages | A person who speaks the language reads every screen | Beta |

## 5. Proposed: how security is staged

Only the number of open faults is published. The stages are described here without saying which faults are in them.

1. **Before the first alpha gate:** everything that can harm one person on their own computer, and a private way to report a fault. Running Studio as a shared server is hidden.
2. **Before the beta:** who may see and change what when several people share an installation, and everything else that is known.
3. **During the beta:** a second reading of the whole program by somebody who did not write the repairs.
4. **Before Gold:** no known fault is open.

## 6. Proposed: how the installers are built

GitHub lends computers that run Linux, Windows and macOS. Python programs of this kind cannot be built for one system on another, so each system's installer is built on a computer of that system, and then installed and tested there. `docs/en_US/native_packaging_and_driver_packs.rst` describes the program files and the driver packs.

1. Done on 1 January 2027: GitHub Actions may use the published building blocks it needs. The runs start now. Several fail, because they use an older Python or miss a file (finding 381).
2. In progress: make the small Linux program start without Python being installed, with SQLite only. The first one was made on 1 January 2027 with `tools/packaging`, and runs on the computer that made it with an empty home folder and nothing of the project or of a Python from that computer. A computer that has never had Studio has not been tried.
3. Do the same on Windows and macOS.
4. Add the client libraries of the other five databases.
5. Make the installers, and on a clean computer: install, start, connect to all six, upgrade and remove.
6. Later: sign them. Until then Windows and macOS warn that the program is not signed, and the download page has to say so.

## 7. Still to decide

1. The limits of the tests in section 4, and the stages for security in section 5.
2. How an installer may bring a driver that is under the GPL. Somebody who knows licences has to confirm it.

## 8. Parts under the GPL (owner, 1 January 2027)

The JavaScript notation tools under the GPL are not part of the first public installer. Studio replaces them before then with its own host-side Python implementations of the ScratchBird Notation standard, under the PostgreSQL Licence. The JavaScript tools stay available in the ScratchBird Notation project under their own licence. The plan is in `docs/NOTATION_TOOLS.md`. The new tools are finished first; the installer does not merely leave the old ones out.

Database drivers by others are outside Studio's code. Studio uses a driver without changing it, or writes its own from scratch. Many of the old pgAdmin interfaces are being dropped, and a library that only they need can go with them. Read in the code on the same day:

| Package | Licence | Where it is used | What the decision means |
|---|---|---|---|
| `mysql-connector-python` | GPL 2 with an exception for open-source programs | MySQL connections | **Changed today** by `tools/driver_patches` (query attributes, metadata before execution). One driver of our own replaces both. |
| `mariadb` | LGPL | MariaDB connections | **Changed today** by `tools/driver_patches` (exact dates and times, errors while fetching). One driver of our own replaces both. |
| `pglast` | GPL 3 or later | The PostgreSQL provider's own modules import it to read SQL | Not a driver, so the rule does not cover it. Replaced on 2 January 2027 by our own layer over `libpg_query` (BSD licence). |
| `libgravatar` | GPL 3 | One function of the old pgAdmin browser, for the picture beside a user's name | Removed on 1 January 2027, with the picture and its setting. |

These are four conditions of the release gate for Alpha 0.4:

| No. | Condition | Done when |
|---|---|---|
| 16 | Studio's own notation tools | Done on 2 January 2027. Studio's own code reads stored catalogs and data back (NT-CON-8), combines two versions (NT-CON-9) and checks catalogs and data (NT-VER-5). `tools/packaging/check_program.py` looks for the JavaScript tools in every build. The rest of the notation tools stays in gate 3. |
| 17 | A driver of our own for MySQL and MariaDB | One driver, written from scratch from the published protocol, passes the tests that the changed drivers pass now, and `tools/driver_patches` no longer changes a driver. |
| 18 | Reading PostgreSQL's SQL without `pglast` | Done on 2 January 2027. `sql_tree.py` in the PostgreSQL provider reads and writes SQL with `libpg_query`, built by `tools/development/postgresql_parser.py`. `tools/tests/test_postgresql_sql_tree.py` keeps `pglast` out. |
| 19 | No picture from another website | Done on 1 January 2027. `tools/tests/test_no_outside_picture.py` keeps it out. |

The stand-alone program holds only the packages in `tools/packaging/packages.json`, each with its licence and what it is for. Its build stops when another one slips in, when one is missing or when one is under the GPL, and it copies the licence text of each package into the program.
