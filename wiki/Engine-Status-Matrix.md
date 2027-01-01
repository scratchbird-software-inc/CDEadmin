# The six databases at a glance (Alpha 0.4)

ScratchBird Studio Alpha 0.4 is for six databases. Each has its own page with the full detail. This page shows them side by side and explains the words we use to describe progress.

## How we describe progress

| Word | Meaning |
| :--- | :--- |
| **Implemented** | Built, in the app, and automated tests exist. It does not mean that a person has tried it, or that every step was run against a live server; each page says where that is the case. |
| **In progress** | Only partly there: some of it does not work or cannot be opened yet, it depends on an outside vendor tool, or it has not been proven against a live server. A feature that needs an outside command-line tool stays here until Studio does the job itself. |
| **Planned** | Not built yet, and intended. |
| **Not planned** | Deliberately left out of Alpha 0.4, with the reason (for example a closed-source feature). |

## Side by side

| | [PostgreSQL](Engine-PostgreSQL) | [MySQL](Engine-MySQL) | [MariaDB](Engine-MariaDB) | [Firebird](Engine-Firebird) | [SQLite](Engine-SQLite) | [DuckDB](Engine-DuckDB) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Versions | Any version the PostgreSQL project supports | 8.4 LTS and 9.7 LTS | 10.11 up; 12.2.2 is the reference | 5.0.4 tested; 3.0 and 4.0 accepted | 3.35.0 up; 3.53.0 is the reference | 1.5.2 and 2.0.1 both supported |
| Kinds of object known | 52 | 37 | 37 | 30 | 16 | 16 |
| Operations defined | 81 | 123 | 94 | 44 | 214 | 35 |
| Client library comes with a Studio package | Named in the installer's list | No, developer set-up only | No, developer set-up only | Named in the installer's list | Part of Python | No, developer set-up only |
| Tree that opens by default | The older, inherited one | The common one | The common one | The common one | The common one | The common one |
| Opened data in the demo (December 2026) | Yes, after a fix on 15 Dec | Yes | Yes | Yes | Yes | Yes |
| Table editor with a SQL preview | Properties form with a SQL tab | Yes | Yes | Yes | Yes | Yes |
| Change an existing column in the table form | Yes | Yes | No, refused | No, refused | No, refused | No, refused |
| Show a query plan without running the query | Yes | No | No | Yes, as text | No | No |
| Test restore of a backup | No | No | No | Yes | Yes | Yes |
| Main outside-tool dependence still open | PostgreSQL's own programs, to combine incremental backups and for five server tasks | MySQL Shell, XtraBackup, Percona Toolkit | `mariadb-backup`, `mariadb-upgrade` and the offline repair tools | `nbackup` and `gfix` in replication set-up | `sqlite3` for renames and shell inspection | None recorded |
| Closed-source features left out | EDB Advanced Server | MySQL Enterprise masking | No specific item identified yet | None recorded | Not applicable | Not applicable |

Counts were recounted from the source on 13 December 2026 and operation counts were checked again on 19 December 2026; only PostgreSQL changed (78 to 81). They count what is declared in the program, not what has been proven. Some of these entries cannot be opened yet.

## Things to know before you rely on this

- **PostgreSQL** still opens the older, inherited tree and menu by default. The newer tree can be switched on for each server. Making it the default is planned work.
- **Client libraries.** No Studio package brings the MySQL, MariaDB or DuckDB client library yet (finding 354). A person who installs a package cannot open those connections. Planned driver packs are meant to solve this.
- **Tried by a person.** Only one part of Studio, the Data Developer module, has been tried from start to end in a browser, with SQLite files. The other parts were checked by reading the code and by automated tests.
- **Open faults.** Reading the code on 31 December 2026 found many faults that are not repaired yet. Each engine page names the ones that matter for that database. The full text is in the [list of findings](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md).
- **Automated tests** were run for all six against live servers on 19 December 2026 (PostgreSQL 18.3, MySQL 9.7.0, MariaDB 12.2.2, Firebird 5.0.4, SQLite 3.53.0, DuckDB 1.5.2 and 2.0.1). Results: PostgreSQL 1,913 passed; MySQL 2,842 passed, 3 skipped; MariaDB 565 passed, 1 failed (a mismatched proof checksum, fixed afterwards), 1 skipped; Firebird 11,656 passed with all 300 files in one process (7 failures found and fixed the same day); SQLite 1,370 passed, 48 skipped; DuckDB 1,065 passed on 1.5.2 and 1,064 passed, 1 skipped on 2.0.1. These are the automated test suites, not browser click-throughs, and the engine pages say what each run did not cover.
- **Screenshots** on the engine pages were taken from the running demo on 31 December 2026. Problems we noticed are listed on each page.

Back to [Home](Home).

*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
