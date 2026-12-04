# BI questions and dashboards: QA review (web interface)

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). A dated QA log (started 1 December 2026, against the web interface of the first-pass BI), not a description of current behaviour; its own note says its open defects were folded into the Analytics module specification (`docs/ANALYTICS_MODULE.md` section 16). The steps and results were not repeated. The demonstration sign-in details it quotes are the seeded test account of the local demonstration estate.*

Status: in progress. Started 2026-12-01 against the web interface only; Electron follows once the web
interface works. PostgreSQL Licence.

> **2026-12-02:** the BI Questions & Dashboards designer, the BI Library and BI Jobs are being merged into one Analytics module
> (`docs/ANALYTICS_MODULE.md`). The open defects below (U1 to U8) are acceptance items there (its section 16); U1 to U3 are
> already folded into the job model.

## Environment

- Start: `eval "$(.venv/bin/python tools/development/firebird_runtime.py --env)"; bash tools/development/demo.sh up --mode web`
- Open `http://127.0.0.1:5051/?key=cdeadmin-demo`, sign in as `Dalton@local.invalid` (password and database
  key `CDEadminDemo-2026!`), then Applications > BI Questions & Dashboards.
- `demo.sh up` now seeds the BI samples (`tools/development/seed_bi_samples.py`, idempotent): six questions and
  one dashboard in project "Analytics BI", over the demonstration SQLite database. Each question keeps the
  real result rows as its preview.

| Sample | Kind | Chart |
| --- | --- | --- |
| Work orders by status | question (SBsql) | bar |
| Work orders by priority | question (SBsql) | pie |
| Customers by region | question (SBsql) | table |
| Assets by type | question (SBsql) | bar |
| Total work orders | question (SBsql) | KPI |
| Open work orders (SQL) | question (read-only SELECT) | table |
| Service operations overview | dashboard (6 cards) | composed |

## Defects fixed in this pass

| # | Symptom | Cause | Fix | Test |
| --- | --- | --- | --- | --- |
| D1 | Saving a question showed "Cannot read properties of undefined (reading 'version')", and the next save "Design head_version is 2, expected 1" | The BI save routes answer `{saved: {design}, question}`; the client read `res.design`, so after a successful save it never reloaded and kept the old head version | `savedVersionOf()` in `sharedDesignLibrary.js` reads either shape and is used at every save site (BI, cube, screen mesh, base save) | `DDNSavedVersion.spec.js` |
| D2 | The BI library listed nothing even when designs existed | The library asks for `kind=question,dashboard`; `DesignStore.list_designs` compared that as one literal kind | `list_designs` accepts a comma-separated list | `test_list_designs_accepts_several_kinds_at_once` |

Verified in the browser after the fix: two consecutive saves both report "Saved BI checkpoint"; the library
lists all samples; "Work orders by status" draws closed 1, open 2, scheduled 1 from the demo database.

## Defects found, not yet fixed

Severity: A = a basic task cannot be done, B = confusing or wrong, C = polish.

| # | Sev | Finding | Where |
| --- | --- | --- | --- |
| U1 | A | The designer cannot run a question against live data. The chart draws `preview_rows` stored in the design (placeholder Q1-Q4 42/68/55/89 for a new question). There is no Run, Refresh data or result-table control, and no route that executes a stored question. | `BIDesignerSurface.jsx`, `design_store/routes.py` |
| U2 | A | The Structured Query Builder asks for Base Schema, Base Table, Alias and Endpoint ID as free text, defaulting to `main` / `orders` / `default-endpoint`, none of which exist in the demo databases. No table or column browser, no connection picker. | Structured SBsql Query dialog |
| U3 | A | New designs get "Target Endpoint ID" as a free-text field (`default-endpoint`); the status bar then claims "Engine: sqlite" for a connection the user never chose. | New BI design dialog |
| U4 | B | Ribbon icons were generated as placeholders (owner, 2026-12-01) and must be reviewed and replaced. Icon-only buttons with language-specific hover text are intended; several commands currently share one glyph. | all ribbon tabs |
| U5 | B | An error banner stays across tabs and after unrelated actions; it is not dismissed by the next successful action. | designer chrome |
| U6 | B | The right-hand Properties drawer and the left drawer have a collapse control but no obvious way back once collapsed (reported by the reviewer; to be reproduced and fixed). | designer layout |
| U7 | B | "Branch Draft" gives no feedback when it is not applicable; "Accessible Data Table" is a toggle with no visible state. | Design / Chart tabs |
| U8 | C | The library names have a "(question)" suffix that truncates in the narrow drawer; no icons distinguish question from dashboard. | library tree |

## Test matrix (button by button)

Smoke level done for the question designer: every ribbon command was clicked and opened its dialog or acted.
Deeper per-dialog testing (each field, each submit and cancel, each error path) is still to do.

| Surface | Control | Opens / acts | Deep-tested |
| --- | --- | --- | --- |
| Library | New BI design, Refresh, tree open | yes | partly |
| Design tab | Save Draft | yes (D1 fixed) | yes |
| | In Progress, In Review | yes (status advances) | yes |
| | Accept, Checkpoints & Diff, Git Sync, Where Used | dialogs open | no |
| | Branch Draft, Export DDN | acts, banner shown | no |
| Query & Cards | Structured Query Builder, Parameters & Review Flags | dialogs open | U2 found |
| Chart & Accessibility | Axis & Number Formatters, Accessible Data Table | opens / toggles | no |
| SQL & AI Draft | Compile Dialect SQL, Import SQL, BYOK AI Draft | dialogs open | no |
| Outward & Kiosk | Subscriptions & Alerts, Embed Switch, Dashboard Server & Kiosk Fleet | dialogs open | no |
| Dashboard designer | all | not started | no |
| Import (Superset / Metabase) | all | not started | no |
| Chart surface | Fit, zoom, Export SVG | not started | no |

## Needs an owner decision before fixing

U1-U3 are now part of the BI job model (`ANALYTICS_JOB_MODEL.md`): the connection picker uses the currently opened connections, the datasource dialog replaces the free-text table fields, and the run route follows from live and cached datasources. U1-U3 need design work, not patches: a connection picker backed by the registered servers, a catalog browser
for tables and columns, and a stored-question execution route with the result policy applied. U4-U6 are a
layout and labelling pass under `docs/en_US/ui_unified_design.rst` (object-centric, declarative, labelled
commands).
