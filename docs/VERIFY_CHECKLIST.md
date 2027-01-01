# Verify checklist (Wave 0)

**Status: working checklist, 3 December 2026. Compiled from every row the specifications mark *verify*, and from the "?" cells in the two limits tables. Nothing here has been checked yet: every row is Open.**

*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day from the specifications named in each row.*

**What this is for.** `docs/ALPHA04_WORK_ORDER.md` Wave 0 says every **verify** row gets a live check before anyone relies on it, and risk 8 warns that any of them may hide a larger gap. This list turns each into a task: what to check, how, and what it needs. A row is closed by recording the result in the owning specification and writing the date here.

**Kinds of check.** *Read* = read the code, no running system needed. *Run* = run the app or a test. *Live engine* = needs a running database of that engine. *Browser* = click through in the running application. *External* = needs a tool or team outside the repository.

## 1. Data & Engine Manager (`docs/DATA_ENGINE_MANAGER.md`)

| # | Row | What to check | How | Kind |
| --- | --- | --- | --- | --- |
| V-DM-01 | DM-TREE-04 | Search Objects reaches every object kind on all six engines | Search a known object of each kind on each engine | Live engine, browser |
| V-DM-02 | DM-MENU-03 | The "Generate SQL" handlers work (they were not traced) | Trace the handlers; generate SQL for a table on each engine | Read, then run |
| V-DM-03 | DM-MENU-06 | The inherited PostgreSQL tools are reachable for the other five engines | Open each engine's admin workspace and each tool declared in `tools.json` | Browser |
| V-DM-04 | DM-EDIT-04 | Bulk plan and apply reaches the front end | Run a bulk change through the UI for one engine | Browser |
| V-DM-05 | DM-SQL-06 | Notebooks have a store beyond a project asset and a validator | Read the store code; save and reopen a notebook | Read, run |
| V-DM-06 | DM-SQL-07 | Predictive completion and syntax checking cover each dialect as `six_engine_completion.rst` requires | Run the completion fixtures per engine; compare with the PRODUCT-EDIT-01/02 list | Run |
| V-DM-07 | DM-MON-05 | A viewer exists for every engine's dashboard (only two viewer types are registered) | List the viewer types; open each engine's dashboard | Browser |
| V-DM-08 | DM-OPS-01 | Native backup and restore reach, per engine; **PostgreSQL native over the wire** (new, owner 2026-12-03); DuckDB backup and restore | Per engine: run a backup and a restore into a scratch target with the native path | Live engine |
| V-DM-09 | DM-OPS-02 | Import and export reach per engine | Run an import and an export per engine | Live engine |
| V-DM-10 | DM-OPS-06 | Restore-drill history and a "Test restore" operation (a Gap, not a verify; listed here because backup proof depends on it) | Decide the record (see `docs/SPEC_GAP_REGISTER.md`), then check | Read |

## 2. Project Manager (`docs/PROJECT_MANAGER.md`)

| # | Row | What to check | How | Kind |
| --- | --- | --- | --- | --- |
| V-PM-01 | Section 8.2 | The stores named as the incident timeline's sources exist and hold what is claimed (SQL history, job runs, connection events, operation receipts, activity) | Read each store's code and schema; list the fields each gives the timeline | Read |
| V-PM-02 | Section 4 and 13 | The extent of Git support for projects today (`ProjectExplorer.jsx`, `workspace/assets.py`) | Read; create a project, commit, branch | Read, run |
| V-PM-03 | PM-SYS-01 | Support-end dates: PostgreSQL's policy is followed; the others need a maintained table | Collect each engine's published support policy into a table with a source for each | External (published pages) |

## 3. Data Developer (`docs/DATA_DEVELOPER.md`)

| # | Row | What to check | How | Kind |
| --- | --- | --- | --- | --- |
| V-DD-01 | Section 5 | Back-end catalogue comparison and schema plan and apply are wired end to end to the front end | Compare two databases through the UI on one engine | Browser |
| V-DD-02 | Section 5 | ETL: no engine adapters or runner found | Read the ETL framework and the adapter registry | Read |
| V-DD-03 | DD-DEP-03 | What a "pre-deploy snapshot" is for each engine, and its retention | See the limits table below; decide retention | Live engine |
| V-DD-04 | Section 10 | Limits table: fill every "?" cell (below) | One live check per cell | Live engine |

### Data Developer limits table: the "?" cells

| Feature | PostgreSQL | MySQL | MariaDB | Firebird | SQLite | DuckDB |
| --- | --- | --- | --- | --- | --- | --- |
| Structure as files | ? | ? | ? | ? | ? | ? |
| Drift check | ? | ? | ? | ? | ? | ? |
| Pre-deploy snapshot | ? | ? | ? | ? | ? | ? |
| Masked copy | ? | ? | ? | ? | ? | ? |
| ETL endpoint | ? | ? | ? | ? | ? | ? |

30 cells. How to fill each: *Structure as files*: extract the catalogue of a sample database and write one file per object; check the files round-trip into an empty database. *Drift check*: change an object in the database, run the check, confirm it reports it. *Snapshot*: take the engine's own structure snapshot (or state that it cannot) and restore it. *Masked copy*: copy a sample table with masking rules; check masked values and key consistency. *ETL endpoint*: read from and write to the engine through the pipeline adapter.

## 4. Cubes (`docs/CUBES.md`)

| # | Row | What to check | How | Kind |
| --- | --- | --- | --- | --- |
| V-CB-01 | Section 3 | The model layer's semi-additive aggregations, translations and security roles: are they exposed by the designer? | Read `semantic_models/` and the designer | Read |
| V-CB-02 | CB-MOD-08, 13, 14, 15 | Calculated measures, translations, semi-additive measures and security roles | Build one of each in a model and compile a query | Run |
| V-CB-03 | Section 9 | Engine limits table: fill every "?" cell (below) | One compiled query per cell on a live engine | Live engine |

### Cube engine limits: the "?" cells

| Capability | PostgreSQL | MySQL | MariaDB | Firebird | SQLite | DuckDB |
| --- | --- | --- | --- | --- | --- | --- |
| Rollup totals | ? | ? | ? | ? | ? | ? |
| Time intelligence (windows or self-joins) | ? | ? | ? | ? | ? | ? |
| Recursive members (parent-child) | ? | ? | ? | ? | ? | ? |

18 cells. Each: compile a representative cube query for the capability on that engine and run it; record **S** (works), **L** (limited, with the reason) or **N**.

## 5. Design & Planning (`docs/DESIGN_PLANNING.md`)

| # | Row | What to check | How | Kind |
| --- | --- | --- | --- | --- |
| V-DP-01 | Section 6 | The SBN behaviours listed there (what SBN provides and what remains) | Ask the SBN team, through the owner; **waits on the SBN team** | External |
| V-DP-02 | Section 9b | Whether the whiteboard pen and sticky note exist in the SBN profile used (DP-WB-P1) | Ask the SBN team | External |

## 6. Analytics (`docs/ANALYTICS_MODULE.md`): paused

Analytics work is paused until the SBN team is ready. Listed so they are not lost.

| # | Row | What to check | Kind |
| --- | --- | --- | --- |
| V-AN-01 | AN-IMP-03 | Superset and Metabase exports load into a real Superset and Metabase | External (the tools) |
| V-AN-02 | AN-DLV-10 | Per-process rate limiter is a residual risk before multi-process use | Run |
| V-AN-03 | Phase 6 | A live test of each delivery channel | Run, external (mail server) |

## 7. The ScratchBird Engine (`docs/SCRATCHBIRD_SUPPORT.md`)

| # | Row | What to check | Kind |
| --- | --- | --- | --- |
| V-SB-01 | SB-REQ-01 | The identity-first review of how ScratchBird connects | Read the private specification (never copy it into a public file) |
| V-SB-02 | Section 6 | Fill the compatibility table; send section 8 to the ScratchBird project | External |

## 8. Health Reporter, Reporting, User dashboard, Attachments

These specifications carry no **verify** rows. Their open items are in `docs/SPEC_GAP_REGISTER.md`. Three checks worth making in Wave 0 anyway:

| # | What to check | How | Kind |
| --- | --- | --- | --- |
| V-HR-01 | The existing report scheduler and delivery engine can carry the new report features (scheduled and triggered drafts; approved recipients) | Read `report_scheduler/` and `report_delivery/` | Read |
| V-HR-02 | The design store's blob table can hold attachments (50 MB each) and apply a separate limit from the 16 MiB screenshot cap | Read `design_store/`; test a 50 MB blob | Read, run |
| V-HR-04 | The `nagios.cfg` mapping table (`docs/HEALTH_REPORTER.md` section 5.11): the Nagios default values and the presence of six options in every 4.x release were written from memory | Check each against the Nagios Core documentation, or against a real Nagios Core run as an external comparison (decision 7) | External |
| V-HR-05 | The Nagios object-configuration reader (`health_reporter/nagios_parse.py`, `nagios_resolve.py`): template inheritance order (first listed `use` wins), `+` and `null`, which settings are never inherited, comment and escape rules, the list of object types and which attributes name an object, and the reference table | Check each rule against the Nagios Core object-definition documentation, and run a real Nagios Core configuration check as an external comparison (decision 7) over the same sample files | External |
| V-HR-03 | Windows and macOS: the platform teams' engines for the Health Reporter plugins (HR-D10) | Ask the platform teams | External |

## Summary

| Area | Rows | Cells in the limits tables |
| --- | ---: | ---: |
| Data & Engine Manager | 10 | |
| Project Manager | 3 | |
| Data Developer | 4 | 30 |
| Cubes | 3 | 18 |
| Design & Planning | 2 | |
| Analytics (paused) | 3 | |
| ScratchBird Engine | 2 | |
| Health Reporter, Reporting, dashboard, attachments | 5 | |
| **Total** | **32** | **48** |

The work order estimated "about 30 places" marked verify plus many "?" cells; this list agrees (32 rows and 48 cells). Five rows can be closed by reading code alone (V-PM-01, V-DD-02, V-CB-01, V-HR-01, V-SB-01); the rest need a running system, a live engine, or another team.
