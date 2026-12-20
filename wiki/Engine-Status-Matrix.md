# The six databases at a glance (Alpha 0.4)

Alpha 0.4 is for six databases. Each has its own page with the full detail. This page shows them side by side and explains the words we use to describe progress.

## How we describe progress

| Word | Meaning |
| :--- | :--- |
| **Implemented** | Built, in the app, and automated tests exist. It does not always mean every step was run against a live server on a given day; each page says where that is the case. |
| **In progress** | Built or partly built, but it still depends on an outside vendor tool, or has not yet been proven against a live server. A feature that needs an outside command-line tool stays here until ScratchRobin does the job itself. |
| **Planned** | Not built yet, and intended. |
| **Not planned** | Deliberately left out of Alpha 0.4, with the reason (for example a closed-source feature). |

## Side by side

| | [PostgreSQL](Engine-PostgreSQL) | [MySQL](Engine-MySQL) | [MariaDB](Engine-MariaDB) | [Firebird](Engine-Firebird) | [SQLite](Engine-SQLite) | [DuckDB](Engine-DuckDB) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Versions | Any version the PostgreSQL project supports | 8.4 LTS and 9.7 LTS | 10.11 up; 12.2.2 is the reference | 5.0.4 tested; 3.0 and 4.0 accepted | 3.35.0 up; 3.53.0 is the reference | 1.5.2 and 2.0.1 both supported |
| Kinds of object known | 52 | 37 | 37 | 30 | 16 | 16 |
| Operations defined | 81 | 123 | 94 | 44 | 214 | 35 |
| Opens data in the demo (13 Dec 2026) | Not working from the menu yet | Yes | Yes | Yes | Yes | Yes |
| Table editor with a SQL preview | Properties form with a SQL tab | Yes | Yes | Yes | Yes | Yes |
| Main outside-tool dependence still open | `pg_dump` from the menu | MySQL Shell, XtraBackup, Percona Toolkit | The 10.11 and 12.2.2 command-line checkers (some tests skipped on 13 Dec) | `nbackup` and `gfix` in replication set-up | `sqlite3` for renames and shell inspection | None recorded |
| Closed-source features left out | EDB Advanced Server | MySQL Enterprise masking | No specific item identified yet | None recorded | Not applicable | Not applicable |

Counts were recounted from the source on 13 December 2026 and operation counts were checked again on 19 December 2026; only PostgreSQL changed (78 to 81). They count what is built, not what has been proven against a live server.

## Things to know before you rely on this

- **PostgreSQL** still opens the older, inherited tree and menu in the demo. Moving it to the newer tree is planned work.
- **Automated tests** were run for all six against live servers on 19 December 2026 (PostgreSQL 18.3, MySQL 9.7.0, MariaDB 12.2.2, Firebird 5.0.4, SQLite 3.53.0, DuckDB 1.5.2 and 2.0.1). Results: PostgreSQL 1,913 passed; MySQL 2,842 passed, 3 skipped; MariaDB 565 passed, 1 failed (a mismatched proof checksum, fixed afterwards), 1 skipped; Firebird 11,656 passed with all 300 files in one process (7 failures found and fixed the same day); SQLite 1,370 passed, 48 skipped; DuckDB 1,065 passed on 1.5.2 and 1,064 passed, 1 skipped on 2.0.1. These are the automated test suites, not browser click-throughs, and the engine pages say what each run did not cover.
- **Screenshots** on the engine pages were taken from the running demo on 13 December 2026. Problems we noticed while taking them are listed on each page.

Back to [Home](Home).

<!-- Documentation last reviewed: 13 December 2026; test results updated 19 December 2026. Every page named here exists in this directory. -->
