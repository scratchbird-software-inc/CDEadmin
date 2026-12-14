# Reproducible build and test run

One script builds, starts the test servers, runs every test and writes the evidence:

```
bash tools/development/verify_all.sh all                 # build, servers, tests, report, remove servers
bash tools/development/verify_all.sh engines test report # the usual run, once the build exists
bash tools/development/verify_all.sh test report -- -k postgres   # a subset: extra pytest arguments follow --
```

## The Python to use

| Rule | Value |
|---|---|
| Interpreter | CPython **3.14.8**, standard (GIL) build, at `.venv/bin/python` |
| Where it comes from | `bash tools/development/dev.sh interpreter` builds `.native/python` from the 3.14.8 source, linked to the tracked SQLite 3.53.0; `dev.sh python` makes `.venv` from it |
| Never use | the system `python3` (3.12 on this machine: it gives false failures) or another version |
| Free-threaded build (`python3.14t`) | the owner's target, but not yet usable: see FT-1 and FT-2 in `docs/ALPHA400_FINDINGS.md`. This script runs the standard build until those are resolved |
| `PYTHONPATH` | `web` only. Do not add `temp-workarea/pglast-pkg` or other side directories: `.venv` has its own `pglast` |

`verify_all.sh preflight` stops with an instruction if the interpreter is not exactly 3.14.8.

## What it does, in order

1. **preflight**: interpreter, `docker node corepack go cc make git`, the four database images pulled (`postgres:18.3`, `mariadb:12.2.2`, `mysql:9.7.0`, `firebirdsql/firebird:5.0.4`).
2. **build** (only with `build` or `all`): interpreter, `.venv`, then `dev.sh ddn frontend sqlite-config clients`. The DDN copy is refreshed from the current DDN checkout before the web bundle, as `AGENTS.md` requires.
3. **engines**: `live_engines.sh up` (PostgreSQL 18.3 on 56001, MariaDB 56002, MySQL 56003, Firebird 56004, host tools copied out of the images) plus two more PostgreSQL servers: `ut05-pg` (56020, replication enabled, work directory `$UT05_WORK` mounted at the same path) for the physical-backup tests and `qa-pg` (54329, user `qa`, no password) for the schema round-trip tests. It writes `.devstate/live/env.sh`.
4. **test**: sources `env.sh`, then runs `tools/development/test.sh tools/tests` (all Python tests), `make check-gates`, and the JavaScript linter and Jest. Pytest's temporary directory is `../temp-workarea/bt` (outside the repository, because the Firebird release tests refuse evidence inside it, and short, because PostgreSQL Unix sockets are limited to 107 bytes).
5. **report**: reads the results and prints the totals, every failure, and the skips grouped by reason. Exit code 0 only when there are no failures or errors and the gates and Jest pass.
6. **down**: removes the servers.

Do not run two runs at once: they share the servers and the work directories.

## Evidence

`temp-workarea/verify/<UTC time>/` (and `temp-workarea/verify/latest`):
`manifest.txt` (git revision, uncommitted file count, Python and SQLite versions, container image ids, host tool version), `pytest.xml`, `pytest.txt`, `skips.txt`, `gates.txt`, `jest.txt`, `exits.txt`, `summary.txt` (last line `RESULT: PASS` or `RESULT: FAIL`).

## A passing run still has skips

A skip means the test did not run. `skips.txt` lists the reasons; each must be either fixed or recorded with its reason in `docs/ALPHA400_FINDINGS.md` before the run counts as release evidence.
