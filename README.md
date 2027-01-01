# ScratchBird Studio

**One window for many databases.** ScratchBird Studio (SBStudio) lets you look at, query, design and monitor the data in many different database systems from a single application, without losing what makes each one different.

*Alpha 0.4 (in preparation) · open source · PostgreSQL Licence · by ScratchBird Software Inc.*

**Documentation last reviewed: 31 December 2026.** Alpha 0.4 is not released yet. This page describes the development build as it stood on that date; if today is much later, expect it to be out of date. The [documentation status page](docs/DOCUMENTATION_STATUS.md) lists how old every document is.

![ScratchBird Studio showing a database's tables and a live query result](docs/screenshots/10-sql-editor.png)

> **This will be an alpha.** Alpha 0.4 will be the first build we make available to everyone. It is for people to play with, review and give feedback on. **It promises nothing and is not for production use.** Use disposable databases while you evaluate it, and tell us what you find, and read [What works today](#what-works-today).

---

## What can I do with it?

| You want to… | It gives you… |
| :--- | :--- |
| **See what is in a database** | A tree of servers, databases, tables and more, with a live health dashboard for each. |
| **Look at and edit data** | A spreadsheet-like viewer that shows the real rows, with paging and edits you review before they are saved. Sorting and filtering cover only the rows already loaded. |
| **Ask questions in SQL** | An editor with colour, a result grid, and a separate, clearly labelled session for each connection. |
| **Draw and compare designs** | Diagrams of tables and their relations, which you can build from a live database, and a tool that compares the structure of two databases (checked with SQLite and DuckDB so far). Turning a design into changes to a real database does not work well yet. |
| **Turn data into answers** | **Analytics**: jobs made of data sources, charts and dashboards that you can filter, share and refresh. |
| **Keep your work together** | Projects that keep queries, diagrams and notes together and can be kept under Git. |

### A first look

| | |
| :--- | :--- |
| ![Browse a table's rows](docs/screenshots/09-data-viewer.png) **Browse data.** Open any table and see its rows. | ![A database dashboard](docs/screenshots/07-database-dashboard-sqlite.png) **Know your database.** Every database has a dashboard with its size, health and history. |
| ![Right-click menu on a table](docs/screenshots/56-mysql-table-menu.png) **Right-click for actions.** Browse, edit, draw a diagram, generate SQL. | ![Analytics jobs](docs/screenshots/15-analytics-library.png) **Analytics.** Keep your jobs in a library, with their status. |

More pictures and walk-throughs are on the **[wiki tour](wiki/A-tour-of-ScratchBird-Studio.md)**.

---

## Which databases does it work with?

**Alpha 0.4 supports six databases:** PostgreSQL, MySQL, MariaDB, Firebird (server and embedded), SQLite and DuckDB. These are the six we have worked on the longest and tested the most, so they are released first. They are not finished either. Each keeps its own commands, objects and rules: Studio does not force them into one lowest-common-denominator shape.

**The other 18 follow one at a time.** We work on a single database until it passes the same tests and meets the same requirements as the first six, release its support, and then start the next. Until a database has had its turn it is not part of the supported set. The ones coming are listed below.

**We are starting with open-source databases.** All six above are open source. We plan to add support for commercial databases during the beta period, one at a time and to the same standard.

| Kind | Coming next, as each one is ready |
| :--- | :--- |
| **More everyday SQL** | ClickHouse, Dolt, XTDB |
| **Scale-out SQL** | CockroachDB, TiDB, Vitess, YugabyteDB |
| **Fast stores and ledgers** | Redis, Apache Cassandra, FoundationDB, TiKV, Apache Ignite, immudb |
| **Documents, graphs, search, vectors, time series** | MongoDB, Neo4j, OpenSearch, Milvus, InfluxDB |

Studio began as the tool for building **ScratchBird**, our Convergent Data Engine, and is meant to become its native console. **ScratchBird support is not in Studio yet:** large parts of ScratchBird are being rewritten, so the work waits until it is ready, and there is no date (see [the specification](docs/SCRATCHBIRD_SUPPORT.md)). **Studio works fully on its own:** you do not need to install ScratchBird, and it keeps its own files in an embedded database that ships inside Studio (FirebirdSQL for now).

---

## What works today

This is taken from an audit of **31 December 2026**. An AI read the code of every module and ran its tests. A control counts only when it does its whole job; one that is half done counts as not done.

| Part | Done | Controls or jobs that work |
| :--- | :--- | :--- |
| **Data & Engine Manager** | 27% | 156 of 396 |
| **Project Manager** | 18% | 114 of 311 |
| **Analytics** | 46% | 107 of 176 |
| **Design & Planning** | 18% | 56 of 185 |
| **Reporting** | 37% | 60 of 110 |
| **Data Developer** | 32% | 107 of 214 |
| **Health Reporter** | 17% | 35 of 165 |
| **User Dashboard** | 27% | 30 of 94 |
| **Other database engines** | 18% | 119 of 385 |
| **Notation tools** | 25% | 15 of 40 |

The percentage is weighted by how large each piece of work is, so it does not match a simple count.

What to know before you try it:

- **It is unfinished, and we would rather say so.** Most screens have parts that work beside parts that do not. We found over 200 faults while making this audit, and they are listed in [docs/ALPHA400_FINDINGS.md](docs/ALPHA400_FINDINGS.md). Please add to the list.
- **There are 41 known security faults that are not fixed yet.** We publish the number and not the details. Do not run this build where other people can reach it.
- **Only one module, Data Developer, has been tried from start to end in a browser.** The others were checked by reading the code and running tests.
- **PostgreSQL still opens an older tree and menu.** Moving it to the same tree as the other databases is planned.
- **Some work still needs a database vendor's own command-line tool.** We are replacing those one by one. Each database has its own page: [PostgreSQL](wiki/Engine-PostgreSQL.md), [MySQL](wiki/Engine-MySQL.md), [MariaDB](wiki/Engine-MariaDB.md), [Firebird](wiki/Engine-Firebird.md), [SQLite](wiki/Engine-SQLite.md), [DuckDB](wiki/Engine-DuckDB.md), and [all six side by side](wiki/Engine-Status-Matrix.md).
- **These parts send data out, and start switched off:** alerts, e-mailed reports, embedded dashboards, the dashboard server and AI drafting. A person has to turn each one on. Git and copying data send it only where you tell them to.
- **"Supported" does not mean you can depend on it.** It means we are working on that database now. Do not use a database you cannot afford to lose.

How we count, and what each word means, is in [docs/STATUS_REPORT.md](docs/STATUS_REPORT.md).

---

## Try it

Installers are not published yet. Until they are, you build Studio from the source; the guide below is written step by step.

1. **[Getting started](wiki/Getting-Started.md)**: install, connect to your first database, run your first query.
2. **[Developer setup](docs/DEVELOPER_SETUP.md)**: the build instructions for Windows, macOS and Linux.
3. **Want a ready-made demo?** `bash tools/development/demo.sh up` starts Studio with sample databases (Linux and WSL2).

---

## Learn more

| | |
| :--- | :--- |
| 📖 **[Wiki](wiki/Home.md)** | Guides for people using Studio, with screenshots. |
| 🧭 **[Tour](wiki/A-tour-of-ScratchBird-Studio.md)** | A picture-by-picture walk through the application. |
| ❓ **[Words explained](wiki/Glossary.md)** | What "connector", "job" and "SBN" mean. |
| 🛠 **[Troubleshooting](wiki/Troubleshooting.md)** | When something does not work. |
| 🌐 **[Project site](https://scratchbird-software-inc.github.io/CDEadmin/)** · **[Product page](https://scratchbird.ca/robin)** | The public face of the project. |

---

## For developers and contributors

Studio is a Python/Flask server with a React interface and an Electron desktop shell.

- `web/` is the server, the interface and the tests (`web/CDEadmin.py` starts it). `web/pgadmin/cdeadmin/` holds the database adapters and workspaces.
- `runtime/` is the desktop shell. `tools/` holds the development launchers, demo databases and checks. `docs/` holds the specifications and guides.
- `master` is the shared development branch; the website is published from `gh-pages`, kept separate.
- Start with [CONTRIBUTING.md](CONTRIBUTING.md), [docs/DEVELOPER_SETUP.md](docs/DEVELOPER_SETUP.md) and [tools/development/README.md](tools/development/README.md). The architecture is in [docs/en_US/cdeadmin_architecture.rst](docs/en_US/cdeadmin_architecture.rst); the Analytics design is in [docs/ANALYTICS_MODULE.md](docs/ANALYTICS_MODULE.md).
- Diagrams use **ScratchBird Notation (SBN, formerly DDN)**, a separate open project; the build refreshes it for you (`bash tools/development/dev.sh ddn`).

Minimal Linux / WSL2 build:

```bash
git clone https://github.com/scratchbird-software-inc/CDEadmin.git
git clone https://github.com/scratchbird-software-inc/Diagram-Design-Notation.git
cd CDEadmin
bash tools/development/dev.sh doctor
bash tools/development/dev.sh python && bash tools/development/dev.sh frontend && bash tools/development/dev.sh clients
make verify
```

## The name

ScratchBird Studio was called **ScratchRobin** (Robin for short) until 31 December 2026. SBStudio is the short form. The repository is still named `CDEadmin`, and some file names, settings and saved-file formats keep the old names, so that existing set-ups and saved work still open. The diagram notation is also changing its name, from Diagram Design Notation (DDN) to **ScratchBird Notation (SBN)**; its files still end in `.ddn`.

## How it is made

ScratchBird Studio is built with heavy AI assistance under human direction and review, and we are moving to a process where several AI models write and independently review each other's changes before a person merges them. Outside contributions are welcome under the PostgreSQL Licence; see [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence, history and security

ScratchBird Studio is released under the **PostgreSQL Licence** ([LICENSE](LICENSE), [NOTICE](NOTICE)). It began as an independent hard fork of **pgAdmin 4 (version 9.17)** and is not affiliated with or endorsed by the pgAdmin Development Team ([how we treat the fork](docs/en_US/cdeadmin_hard_fork.rst)).

Found a security problem? Please read [SECURITY.md](SECURITY.md) first, and do not put the details in a public issue.
