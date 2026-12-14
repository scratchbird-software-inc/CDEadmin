# ScratchRobin

**One window for many databases.** ScratchRobin (we call it **Robin**) lets you look at, query, design and monitor the data in many different database systems from a single application, without losing what makes each one different.

*Alpha 0.4 (in preparation) · open source · PostgreSQL Licence · by ScratchBird Software Inc.*

**Documentation last reviewed: 3 December 2026.** Alpha 0.4 is not released yet. This page describes the development build as it stood on that date; if today is much later, expect it to be out of date. The [documentation status page](docs/DOCUMENTATION_STATUS.md) lists how old every document is.

![ScratchRobin showing a database's tables and a live query result](docs/screenshots/10-sql-editor.png)

> **This will be an alpha.** Alpha 0.4 will be the first build we make available to everyone. It is for people to play with, review and give feedback on. **It promises nothing and is not for production use.** Use disposable databases while you evaluate it, and tell us what you find, and read [What works today](#what-works-today).

---

## What can I do with it?

| You want to… | Robin gives you… |
| :--- | :--- |
| **See what is in a database** | A tree of servers, databases, tables and more, with a live health dashboard for each. |
| **Look at and edit data** | A spreadsheet-like viewer that shows the real rows, with sorting, paging and safe, reviewable edits. |
| **Ask questions in SQL** | An editor with colour, a result grid, and a separate, clearly labelled session for each connection. |
| **Draw and compare designs** | Entity-relationship diagrams you can build from a live database, and a comparison tool that shows exactly what differs between two schemas. |
| **Turn data into answers** | **Analytics**: jobs made of data sources, charts and dashboards that you can filter, share and refresh. |
| **Keep your work together** | Projects that keep queries, diagrams and notes together and can be kept under Git. |

### A first look

| | |
| :--- | :--- |
| ![Browse a table's rows](docs/screenshots/09-data-viewer.png) **Browse data.** Open any table and see its rows. | ![A database dashboard](docs/screenshots/07-database-dashboard-sqlite.png) **Know your database.** Every database has a dashboard with its size, health and history. |
| ![Right-click menu on a table](docs/screenshots/08-table-context-menu.png) **Right-click for actions.** Browse, edit, draw a diagram, generate SQL. | ![Analytics jobs](docs/screenshots/15-analytics-library.png) **Analytics.** Keep your jobs in a library, with their status. |

More pictures and walk-throughs are on the **[wiki tour](wiki/A-tour-of-ScratchRobin.md)**.

---

## Which databases does it work with?

**Alpha 0.4 supports six databases:** PostgreSQL, MySQL, MariaDB, Firebird (server and embedded), SQLite and DuckDB. These are the six we took all the way to the level of support we demand, which is why they are the ones we are releasing first. Each keeps its own commands, objects and rules: Robin does not force them into one lowest-common-denominator shape.

**The other 18 follow one at a time.** We work on a single database until it passes the same tests and meets the same requirements as the first six, release its support, and then start the next. Until a database has had its turn it is not part of the supported set. The ones coming are listed below.

**We are starting with open-source databases.** All six above are open source. We plan to add support for commercial databases during the beta period, one at a time and to the same standard.

| Kind | Coming next, as each one is ready |
| :--- | :--- |
| **More everyday SQL** | ClickHouse, Dolt, XTDB |
| **Scale-out SQL** | CockroachDB, TiDB, Vitess, YugabyteDB |
| **Fast stores and ledgers** | Redis, Apache Cassandra, FoundationDB, TiKV, Apache Ignite, immudb |
| **Documents, graphs, search, vectors, time series** | MongoDB, Neo4j, OpenSearch, Milvus, InfluxDB |

Robin is being built for **ScratchBird**, our own database, and is meant to become its native console. **ScratchBird support is not in Robin yet:** it is planned for Alpha 0.4 (see [the specification](docs/SCRATCHBIRD_SUPPORT.md)). **Robin works fully on its own:** you do not need to install ScratchBird, and it keeps its own files in an embedded database that ships inside Robin (FirebirdSQL for now).

---

## What works today

Alpha means unfinished, and this release is still being finished. Here is the honest state as of **13 December 2026**:

- **Robin has seven modules, and each has its own section on the [website page](website/modules.html) and in the [module map](docs/MODULE_MAP.md):** Data & Engine Manager, Analytics, Project Manager, Design & Planning, Reporting, Data Developer and Health Reporter, with a user dashboard they share. The Data & Engine Manager is one of the seven.
- **The Analytics module is being finished now.** Jobs, data sources, displays, dashboards, a library with sharing, and alerts, e-mailed reports, embeds, a dashboard server and AI drafting (all switched off by default) are built. Still to do: the Monitor and settings screens, the cube explorer and cube data source, and retiring the older BI screens once the owner has accepted the conversion report.
- **The Data & Engine Manager has a status page for each of the six databases**, with screenshots and a strict split into implemented, in progress, planned and not planned: [PostgreSQL](wiki/Engine-PostgreSQL.md), [MySQL](wiki/Engine-MySQL.md), [MariaDB](wiki/Engine-MariaDB.md), [Firebird](wiki/Engine-Firebird.md), [SQLite](wiki/Engine-SQLite.md) and [DuckDB](wiki/Engine-DuckDB.md), side by side in [the matrix](wiki/Engine-Status-Matrix.md). A feature that still needs an outside vendor command-line tool counts as *in progress* until ScratchRobin does the job itself.
- **Project Manager and Health Reporter are mostly planned** (only a store and a Nagios configuration reader exist). Design & Planning, Reporting and Data Developer have first screens and are unfinished; see the [module map](docs/MODULE_MAP.md).
- **The ERD designer gets only surface fixes for now.** It will be tested against all supported databases when we return to it; until then, treat what the pictures show as a sample, not a promise. Reading a live catalog into a diagram has been run through the interface for PostgreSQL and SQLite only.
- **Six databases are supported:** PostgreSQL, MySQL, MariaDB, Firebird, SQLite and DuckDB. The other 18 will be released one at a time, each when it meets the same tests and requirements. The [status table](docs/en_US/implementation_status.rst) says exactly what has been checked for each.
- **Some screens are rough.** We keep a list of what we know is not right yet in [docs/ALPHA400_FINDINGS.md](docs/ALPHA400_FINDINGS.md). Please add to it.
- **Nothing sends your data anywhere by itself.** Alerts, e-mailed reports, embedded dashboards, a dashboard server and AI drafting all exist but are **switched off** until a person with the right access turns each one on.
- **An alpha promises nothing.** "Supported" for a database means it has reached the level we are aiming for, not that you can depend on it yet. Do not point Robin at a database you cannot afford to lose. Your feedback is the point of this release: please open an [issue](https://github.com/scratchbird-software-inc/CDEadmin/issues).

---

## Try it

Installers are not published yet. Until they are, you build Robin from the source; the guide below is written step by step.

1. **[Getting started](wiki/Getting-Started.md)**: install, connect to your first database, run your first query.
2. **[Developer setup](docs/DEVELOPER_SETUP.md)**: the build instructions for Windows, macOS and Linux.
3. **Want a ready-made demo?** `bash tools/development/demo.sh up` starts Robin with sample databases (Linux and WSL2).

---

## Learn more

| | |
| :--- | :--- |
| 📖 **[Wiki](wiki/Home.md)** | Guides for people using Robin, with screenshots. |
| 🧭 **[Tour](wiki/A-tour-of-ScratchRobin.md)** | A picture-by-picture walk through the application. |
| ❓ **[Words explained](wiki/Glossary.md)** | What "connector", "job" and "DDN" mean. |
| 🛠 **[Troubleshooting](wiki/Troubleshooting.md)** | When something does not work. |
| 🌐 **[Project site](website/index.html)** · **[Product page](https://scratchbird.ca/robin)** | The public face of the project. |

---

## For developers and contributors

Robin is a Python/Flask server with a React interface and an Electron desktop shell.

- `web/` is the server, the interface and the tests (`web/CDEadmin.py` starts it). `web/pgadmin/cdeadmin/` holds the database adapters and workspaces.
- `runtime/` is the desktop shell. `tools/` holds the development launchers, demo databases and checks. `docs/` holds the specifications and guides.
- `master` is the shared development branch; the website is published from `gh-pages`, kept separate.
- Start with [CONTRIBUTING.md](CONTRIBUTING.md), [docs/DEVELOPER_SETUP.md](docs/DEVELOPER_SETUP.md) and [tools/development/README.md](tools/development/README.md). The architecture is in [docs/en_US/cdeadmin_architecture.rst](docs/en_US/cdeadmin_architecture.rst); the Analytics design is in [docs/ANALYTICS_MODULE.md](docs/ANALYTICS_MODULE.md).
- Diagrams use the open **Diagram Design Notation (DDN)** project; the build refreshes it for you (`bash tools/development/dev.sh ddn`).

Minimal Linux / WSL2 build:

```bash
git clone https://github.com/scratchbird-software-inc/CDEadmin.git
git clone https://github.com/scratchbird-software-inc/Diagram-Design-Notation.git
cd CDEadmin
bash tools/development/dev.sh doctor
bash tools/development/dev.sh python && bash tools/development/dev.sh frontend && bash tools/development/dev.sh clients
make verify
```

## How it is made

ScratchRobin is built with heavy AI assistance under human direction and review, and we are moving to a process where several AI models write and independently review each other's changes before a person merges them. Outside contributions are welcome under the PostgreSQL Licence; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence, history and security

ScratchRobin is released under the **PostgreSQL Licence** ([LICENSE](LICENSE), [NOTICE](NOTICE)). It began as an independent hard fork of **pgAdmin 4 (version 9.17)** and is not affiliated with or endorsed by the pgAdmin Development Team ([how we treat the fork](docs/en_US/cdeadmin_hard_fork.rst)).

Found a security problem? Please read [SECURITY.md](SECURITY.md) and report it privately.
