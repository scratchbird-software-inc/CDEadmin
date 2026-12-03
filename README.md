# ScratchRobin

**One window for many databases.** ScratchRobin (we call it **Robin**) lets you look at, query, design and monitor the data in many different database systems from a single application, without losing what makes each one different.

*Alpha 400 · open source · PostgreSQL Licence · by ScratchBird Software Inc.*

![ScratchRobin showing a database's tables and a live query result](docs/screenshots/10-sql-editor.png)

> **Alpha software.** Alpha 400 is the first build we are making available to everyone. It is good enough to try and tell us what you think, and it is **not approved for production use**. Use disposable databases while you evaluate it, and read [What works today](#what-works-today).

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

Robin knows how to talk to **24 database families**. Each keeps its own commands, objects and rules: Robin does not force them into one lowest-common-denominator shape.

| Kind | Databases |
| :--- | :--- |
| **Everyday SQL** | PostgreSQL, MySQL, MariaDB, Firebird (server and embedded), SQLite, DuckDB, ClickHouse, Dolt, XTDB |
| **Scale-out SQL** | CockroachDB, TiDB, Vitess, YugabyteDB |
| **Fast stores and ledgers** | Redis, Apache Cassandra, FoundationDB, TiKV, Apache Ignite, immudb |
| **Documents, graphs, search, vectors, time series** | MongoDB, Neo4j, OpenSearch, Milvus, InfluxDB |

Robin is built for **ScratchBird**, our own database, and works with it through the same connections.

---

## What works today

Alpha means unfinished. Here is the honest state:

- **The best-tested databases** are the ones in the demo set: PostgreSQL, MySQL, MariaDB, Firebird, SQLite and DuckDB. The others are present but have had less testing; the [status table](docs/en_US/implementation_status.rst) says exactly what has been checked for each.
- **Some screens are rough.** We keep a list of what we know is not right yet in [docs/ALPHA400_FINDINGS.md](docs/ALPHA400_FINDINGS.md). Please add to it.
- **Nothing sends your data anywhere by itself.** Alerts, e-mailed reports, embedded dashboards, a dashboard server and AI drafting all exist but are **switched off** until a person with the right access turns each one on.
- **Not ready for production.** Do not point it at a database you cannot afford to lose.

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

## Licence, history and security

ScratchRobin is released under the **PostgreSQL Licence** ([LICENSE](LICENSE), [NOTICE](NOTICE)). It began as an independent hard fork of **pgAdmin 4 (version 9.17)** and is not affiliated with or endorsed by the pgAdmin Development Team ([how we treat the fork](docs/en_US/cdeadmin_hard_fork.rst)).

Found a security problem? Please read [SECURITY.md](SECURITY.md) and report it privately.
