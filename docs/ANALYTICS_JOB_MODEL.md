# BI jobs, connections, datasources and displays: approved specification

*Refreshed 6 December 2026 for stale phase statements (two passes, see the Refresh section below; the second pass read sections 1 to 15 against code and tests and lists what it could not decide); the requirements and decisions were not re-verified one by one. Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released): the status was checked against Git (the job model's phases are among the Analytics phases 0 to 7 committed on 2 December 2026; see `docs/ANALYTICS_MODULE.md`); the individual requirements and decisions were not re-verified one by one.*


## Refresh, 6 December 2026

Changed (phase table in section 13, evidence read in code and Git; no test was run):

* Phase 4 (Jobs): "conversion ... not started" -> built since, `bi_jobs/legacy_convert.py`, commit `f488b4aa8`.
* Phase 5 (Cache engine): "DuckDB cannot yet" -> built since, `workspace/service.py` `_bi_job_run`, `tools/tests/test_bi_duckdb_reader.py`, commit `eb7326642`.
* Phase 6 (Displays), gaps: "git commit-on-status-change is not wired" -> wired, `bi_jobs/service.py` line 530 (`_auto_commit`); "Not started: stacking and several series, goal lines, legends" -> built (same row; `display.py` `STACKS`, `MAX_SERIES`). The row's other first-slice wording (dashboards in 1 to 4 columns, first-24-row card) is superseded by `docs/ANALYTICS_MODULE.md` P5 and was not rewritten.
* Phase 7 (Kafka forms): "Not started" -> partial (refresh trigger with a topic only; `DatasourceDialog.jsx`, `datasource.py`).

Checked and not decided: the rest of the phase 6 text (live-check claims on the demo) and sections 1 to 12 requirements; not re-verified.

Second pass, 6 December 2026 (sections 1 to 15 and the remaining status statements):

Changed:

* Phase 6, tail of the row ("Not started ..." list): "drill-through" -> built (the same row describes it; `DrillDialog.jsx`, `MAX_DRILL_ROWS = 1000` in `display.py`); annotated in place. "Cross-datasource joins beyond one join of two inputs in the dialog" stays open (the model accepts `MAX_JOINS = 4`, `datasource.py`; the dialog builds one was not re-read).
* Section 15, "Import and export fixtures (from N7)": the plan names `tools/tests/fixtures/bi_interchange/`; that directory does not exist -> marked as not delivered in place (the import tests use inline samples).
* Section 5.3 (Kafka forms in the alpha): marked, only a topic field exists in the code (see the phase 7 row).

Confirmed against code, text unchanged (read, and these test files pass, 281 passed and 1 skipped on 2026-12-06: `test_bi_jobs_core`, `test_bi_job_service`, `test_bi_cache_engine`, `test_bi_job_scheduler`, `test_bi_event_watcher`, `test_bi_join`, `test_bi_superset_import`, `test_bi_superset_export`, `test_bi_metabase_import`, `test_bi_metabase_export`, `test_bi_legacy_convert`, `test_bi_job_ddn`, `test_bi_option_map`, `test_bi_job_display`, `test_bi_git_store`, `test_bi_git_remote`, `test_bi_duckdb_reader`):

* Phase 2: migrations `cde_bi_jobs_v1` (schema 62), `v2` (63), `v3` (64) exist in `web/migrations/versions/`; `bi_local.fdb` in `bi_jobs/local_store.py` and `routes.py`. (Later migrations v4 to v8 exist, schema 69; they belong to the Analytics module, not this row.)
* Phase 3: the routes listed exist in `bi_jobs/routes.py` (`/by-project/<project_ref>`, `/checks`, `/status`, `/revision`, `/type`, `/project`, `/deprecation`, `/run-as`, datasource `cache`, `cache/refresh`, `rows`, `write`); workspace actions `bi_job_catalog`, `bi_job_columns`, `bi_job_preview`, `bi_job_refresh` exist in `workspace/service.py`; procedure catalogs exist for PostgreSQL and Firebird only in `bi_jobs/catalog.py`.
* Phase 5: `scheduler.py` (`RefreshScheduler`), `event_watcher.py` (Firebird events only; a trigger of `event` kind on a connection without a registered database is refused, `service.py` line 311).
* Phase 6: `MAX_TOP_N = 500`, `MAX_RULES = 20`, the option names, `CLICK_MODES`, `MAX_DRILL_ROWS = 1000`, the Git `ALLOWED` subcommand list, the refused transports, `cde_bi_git_credential`, the approval record and `by-project` identity-only read are all in code. No combo, several-measures or second-axis code was found, so those "Not done" statements hold.
* Section 8: jobs of the Common Store type are refused in this build ("arrive with the beta", `service.py` lines 232 and 801), so "Beta, not alpha" holds.
* Review demo: `demo.sh seed-bi` and `--rebuild` exist (`tools/development/demo.py`, `seed_bi_jobs.py`).

Could not decide (marked `unverified 2026-12-06` in place where a sentence makes the claim): the live-checked-on-the-demo statements (they need a running demo, which this pass did not start); the Metabase "own serialization baseline (45 questions and 7 dashboards)" figures (no baseline fixture was found under `tools/tests/fixtures`); the statement that a background refresh cannot use the inherited PostgreSQL connection (`_bi_job_run` opens the caller's own session; the web-session limit was not traced); the 15 interface locales and the "new job strings in all of them" rule in section 11b; the SBN standard revision `a0a26c62` in section 3; the placeholder-icon review in section 11 (U4 is open in `docs/ANALYTICS_QA_REVIEW.md`, nothing newer was read); whether the Superset and Metabase export key names load into the running products (the text itself says not yet).

Status: **APPROVED by the owner, 2026-12-01** (specification, plan and mockups). Implementation follows the phasing in
section 13. Draft 3 applied the owner's answers to Q-A to Q-L and N1 to N12. It builds on the approved mockups (`docs/en_US/design_assets/analytics/`) and the existing BI documents
(`analytics_ui_donor_review.rst`, `analytics_ui_specification.rst`, `analytics_ui_design_definition.rst`); it adds the job, connection,
datasource and cache layers they do not cover. PostgreSQL Licence. Open questions are in section 15.

> **2026-12-02:** this document is now the **Jobs part** of the single Analytics module specification,
> `docs/ANALYTICS_MODULE.md`, which adds the library, dashboards, delivery, sharing, SQL builder (CTEs and windows) and the full
> parity matrix of the earlier BI designer and BI Library. Where the two documents disagree, section 13 of that document says which
> wins. This document stays normative for jobs, connections, datasources, the cache, statuses, credentials, Git and import/export.

## 1. Modules

ScratchBird Studio's modules work and act the same way but serve different purposes, and may share each other's data:

```
BI  <>  Data Navigator  <>  ERD  <>  Projects  <>  any other module
```

- BI uses the **Data Navigator's open connections** (section 4).
- A BI job can be **attached to a project**; the project looks up the job's status (section 9).
- The older ERD/data-design specification belongs to the ERD and data-design modules. It is not the BI
  specification and is not reused for displays.

## 2. Hierarchy

```
User -> Type -> Job -> Connections -> DataSources -> Displays
```

- **Type** is where and how a job is kept (section 8): *private local*, *private common*, *private shared*,
  *public common*. Jobs are grouped by type in the navigator.
- **Job** holds everything: all questions, queries, datasources and displays belong to a job.
- **Connections**, **DataSources**, **Displays** are as described below. Each stage has its own navigator, editor
  and viewer (section 11).

## 3. What the SBN standard already provides

**SBN is a storage medium**, like an xlsx or docx file: the features and options come from the software that reads,
uses and writes it. Where BI needs something SBN cannot yet store, the need is written up in full in
`/home/dcalford/ddn-change-requests/BI_DDN_CHANGE_REQUEST.md` (outside this repository and the SBN directories; the
owner passes it to the SBN agents). Until the standard carries it, ScratchBird Studio's own capture holds the extension
(`tools/dependency_patches/ddn-bi-analytics.md`).

Read from `ScratchBird-Notation/standard` (revision a0a26c62; unverified 2026-12-06, the SBN repository was not read). The job's SBN builds on these; it does **not**
use the SBN projects proof-of-concept code, and ScratchBird Studio extends its own capture where the dialect is short
(the 2026-11-07 consumer-patch rule).

| SBN feature | Where | Use in a job |
| --- | --- | --- |
| `source Name as host\|file\|calculation` with typed settings | `language/09`, `04` | A datasource becomes an SBN `source`; ScratchBird Studio is the `host` provider that supplies rows |
| `data Name from Source` with `mapping`, `key`, `persist reference\|snapshot` | `language/09` | The bound data of a datasource. `persist snapshot` stores the last coherent rows with revision and capture time, which matches a cached datasource |
| `update replace` (whole revision) and `update keyed` (needs a stable key) | `language/09` | Refresh by full copy or by key; the same two modes as the cache refresh |
| Failure keeps the last good revision, marked **stale**; no revision is **unavailable**, never an empty success | `language/04`, `utilities/02` | The cache failure policy and the "stale since" markers |
| A view fed by several sources carries an **input revision vector** | `utilities/02` | A display over several datasources shows which revision of each it is built on |
| `document Name as dashboard` over diagrams, notes and datasets; dashboard stays live under its source bindings; responsive viewport | `language/09`, `CONTRACT` | A job's dashboard display |
| `panels.composed@1` composition profile | `PROFILES` | Composes cards into a dashboard |
| View surfaces `dynamic`, `tv-hd`, `tv-fhd`, `tv-2k`, `tv-qhd`, `tv-4k`, `tv-8k` with fit and scale | `codex/VIEW-SURFACES` | Dashboard sizing, including wall displays |
| Status Draft, In-progress, In-review, Accepted; Accepted records date, time and user; an authorized user can return it to In-review or In-progress | `language/08` | See Q-A: relationship to the job statuses |
| Delivery is a separate authorized operation; rendering never sends anything | `language/09` | Subscriptions, embeds and alerts stay separate reviewed switches |
| AI output is only a proposal; it never sets acceptance | `language/09` | Unchanged |

### Diagram and chart types the SBN supports (for displays)

- **Charts (`chart.*`)**: basic (bar, line, area, pie, scatter), radar, funnel, gauge, candlestick, treemap,
  sankey, quality, histogram, density, qq, quantile dot, dot plot, box plot, violin, beeswarm, top-k, tidy tree,
  radial tree, circle pack, sunburst, packed bubble, heatmap, density heatmap, calendar, parallel coordinates,
  word cloud, arc, force graph, edge bundle.
- **Tables and matrices**: `table.records@1`, `matrix.heatmap`, `matrix.relations`, RACI, CRUD.
- **Maps**: `geo.choropleth`, `geo.symbols`, `geo.outline`.
- **Time**: `timeline.basic`.
- **Panels and canvases**: `panels.basic`, `panels.composed`, scorecard and the business canvases.
- **Diagrams** (usable as displays when a job shows structure, flow or topology): flow, DFD, UML (structure,
  sequence, activity, state machine and others), BPMN, C4, SysML, ArchiMate, network and rack, mind map,
  org/WBS trees, fault and event trees, Petri nets, ERD crow's foot and Chen.

**Scope: everything Metabase and Superset support, in the alpha**, because import and export with both products is
tested in the alpha. The full function set is the normalised list in `analytics_ui_donor_review.rst` (sections 2.1 to 2.9,
forms in section 3) and the screens in `analytics_ui_specification.rst`. This overrides the earlier first-release chart list
(maps, flows, small multiples and annotations were deferred; they are now in). Import and export formats are **both** Superset's ZIP of YAML and Metabase's serialization bundles and API JSON. Row and
column (Domain-level) security is in scope (section 6). A separate **data movement and migration module** owns moving
data; BI only manages its own cache, so the donor review's C14 and C17 are superseded for cached datasources only.
Metabase's enterprise-only items (donor review section 8) are not in scope, because the open edition does not provide them. Each function is stored as
typed properties; the properties SBN lacks are listed in the change request.

## 4. Connections

- The user **selects from the currently open connections** (those open in the Data Navigator). The dialog lists
  them; the user does not type endpoint names.
- The job's connection settings (which connection, database, default account) are **saved in the configuration
  store** (the embedded Firebird database), so the job reopens later.
- A job may use **several connections**; a connection may feed **several datasources**.
- If a saved connection is not open when the job opens, the job shows it as *not connected* and offers to open it.
  It does not silently run on another connection.

## 5. DataSources

A datasource is one **table, view or selectable procedure** on one connection, plus:

- **Columns** used, and any column hidden or redacted.
- **Filter** and **sort** (and a row limit).
- **Account and credentials**, pre-populated from the current connection's settings (section 6).
- **Mode**: *live* or *cached*.
- For a selectable procedure: its input parameters, supplied by fixed values, job parameters or display filters.

### Local (cache-only)

A third mode: the datasource exists **only in the local Analytics database**, with no remote source and no refresh. Typical use: a
lookup or mapping table the user keeps by hand (region groups, targets, labels). It is created from a column list the
user defines, or from a file or a one-time copy, and it can be **edited and written to** by declared write actions
(insert, update, delete forms). It joins to cached datasources locally like any other.

### Live

The query runs **immediately on the remote engine** and nothing is stored locally.

### Cached

The query runs on the remote engine (filter and sort pushed down so only the needed rows are pulled) and the result
is **copied into the local Analytics database**. The display queries the local copy. Pushdown that the remote engine cannot
express falls back to a wider pull plus a local filter, with a visible warning. **Joins across connections** are
always local: every side is a cached datasource and the join runs in the local Analytics database. A join within one
connection may stay remote.

### Cache options

| Option | Meaning |
| --- | --- |
| Sharing | Private to the job, or shareable with other jobs (section 5.2) |
| Refresh | Interval; or an **event** (below); or manual only |
| Refresh method | Full replacement, or incremental by a key or timestamp column (the SBN `replace` and `keyed` modes) |
| Retention period | How long cached rows are kept |
| Maximum table size | Rows and bytes, and what happens at the limit (stop and mark partial, or drop oldest) |
| History | Keep earlier revisions, and how many or for how long |
| Failure policy | Keep the last good copy and mark it stale; retry count and back-off; alert on repeated failure |
| Stale threshold | Age after which a display shows the cache as stale |
| Schema drift | When the remote table changes shape: stop and ask, or adapt the local structure |
| Protection | Redacted columns never reach the cache; optional encryption at rest |
| Quota | Per-user cache size limit; purge on job delete when private |
| First pull limit | Row limit for the first load, with an option to continue |
| Pause rule | Pause refresh while the remote connection is closed |

#### 5.1 Refresh events

A cached datasource can refresh on: an **interval**; a **schedule**; a **server-published event** that the remote
engine raises from server-side code and a client listens for (Firebird events today, SBsql events in the beta);
a **Kafka topic** message; or a **manual** trigger. A datasource may list several.

#### 5.2 Shared caches

A shared cache is one local copy several jobs read. Its identity is the connection, the object, the column set and
the filter. Two jobs asking for the same identity share it; a different filter or column set is a different cache.
The cache is pulled with a stated account (section 6), so sharing it does not widen who can see the remote data
beyond what that account could already read. **[Q-E]**

### 5.3 Kafka

The structures and forms for Kafka datasources (topic, consumer group, offset policy, key and value format, schema,
mapping to columns, retention in the local Analytics database, the lag and last-message indicators) are built for review
in the **alpha**. The ingestion itself is **beta**.

*Status, 2026-12-06: only a refresh trigger with a topic is in the code (`DatasourceDialog.jsx`, `datasource.py` `TRIGGER_KINDS`); the consumer group, offset policy, formats, schema, mapping and lag forms were not found. The mockup `22-kafka-datasource.html` exists.*

## 6. Credentials and running identity

| Setting | Meaning |
| --- | --- |
| **Current user** | The job runs with the credentials of the user who opened it |
| **As user** | The job runs as a named **service account**, used when a project is approved; the service account has its own credentials |

- Pre-populated from the current connection's account when the datasource is created.
- Credentials live in the configuration store, encrypted under the vault key, and **never in the job's SBN text**
  and never in git. In the Common Store a job keeps only the connection reference and the running-identity
  choice; each user resolves *current user* with their own credentials, and a service account's credentials are
  held under its own protection. **[Q-C]**

## 7. Local Analytics database

- A Firebird database, separate from the configuration store (decided 2026-11-29).
- For each cached datasource the system **creates the table structures** that hold the data, from the remote
  metadata, with a type map from the remote engine to Firebird and an explicit choice for any lossy type.
- It holds cache history, refresh logs and, in the beta, live-received Kafka data.
- Cross-connection joins, local filters and aggregations run here, **written in FirebirdSQL** (PSQL). SBsql is an
  expansion of FirebirdSQL, so the beta changes are small; the SQL is produced by one translation layer, not
  scattered. Remote queries are still written in each remote engine's own dialect from the shared query model.
- Firebird is the local and remote system engine for the alpha; **SBsql replaces it in the beta**, so every
  structure is created through a portable layer, not engine-specific SQL scattered in the UI.

## 8. Job types, locations and status

| Type | Kept | Visible to |
| --- | --- | --- |
| Private local | Local store only | The user |
| Private common | Common Store | The user |
| Private shared | Common Store | The user and named users |
| Public common | Common Store | Everyone with access to the Common Store |

- The **Common Store** is an optional remote database. **Beta, not alpha.** Jobs are pushed to it, pulled from it,
  or used directly from it. Firebird now, SBsql in the beta.
- **Status** (owner definitions):

  | Status | Meaning |
  | --- | --- |
  | WIP | Work in progress; only partially implemented |
  | DRAFT | Implemented far enough to be considered shareable |
  | PENDING | Pending review (in review); may be sent back to DRAFT, or approved |
  | APPROVED | Accepted; ready for use and production; **frozen** |
  | DEPRECATED | Kept in the **project**, not the job file: a retired approved job, with a pointer to its replacement or to Archive |

  An **approved job is never edited**. A new copy or revision is made from it and goes through WIP, DRAFT, PENDING and
  APPROVED again; when the revision is approved the project marks the old job DEPRECATED. The SBN stores only the job's
  current display status; **git holds the history**.

  A job's status and type can change, subject to **policy**: the policies set by whoever set up the Common Store.
  One person who does everything themselves is allowed everything their policy allows; with no Common Store, a
  single local user may make every change.
- **Git** may retain a job's history; the job's SBN is the file. A project keeps **all of its components together**
  (jobs and the other modules' items) in one repository. Git is configured at three levels: an application default,
  a **project-wide** setting, and **project-specific overrides**; the most specific wins. Commits happen on status
  change and on an explicit commit, not on every save. There is no per-job override.
- The navigator shows the user's own jobs, common jobs and shared jobs, grouped by type.
- ScratchBird Studio does not provide concurrent editing. Changes made by others are detected when a job is saved or
  moved, as for the other designers.

## 9. Projects

A job can be attached to a project. The project stores the job's identity and reads its **status** (and, once
approved, whether it runs as a service account). The job does not need the project to run. The project's own
status never overrides the job's.

## 10. Job file (SBN)

The job's SBN is its data and the file format for git and import/export. It holds:

- the `source` and `data` declarations of each datasource (without credentials),
- the display views and dashboard document, with their presentation properties,
- the job's status and, for APPROVED, who approved it and when.

It does **not** hold: credentials, cache contents, refresh logs, or runtime state. Those live in the configuration
store and the local Analytics database. **[Q-F]**

## 11. Navigators, editors and viewers by stage

| Stage | Navigator | Editor | Viewer |
| --- | --- | --- | --- |
| Type | Types as groups (private local, private common, private shared, public common) | Move a job between types | Counts and status per type |
| Job | Jobs in a type, filter by status | Job properties: name, status, type, sharing, project, git | Job summary |
| Connections | Connections in the job | **Connections dialog**: choose among the open connections | Connection state |
| DataSources | Datasources by connection | **Datasource dialog**: object, columns, filter, sort, account, mode, cache options, events | Data preview, row count, last refresh, stale state |
| Displays | Displays in the job | Display designer on the shared SBN libraries (all chart, table, map and diagram profiles above) | Display viewer |

Ribbon buttons are icon-only with language-specific hover text. The icons now in place were generated as
placeholders and **must be reviewed and replaced** (tracked in `ANALYTICS_QA_REVIEW.md`, U4).

## 11b. Display options and internationalisation

BI inherits the Data Navigator's shell, tokens and rules (`data_navigator_surfaces.rst` DN-14, `analytics_ui_design_definition.rst`
sections 3 and 9). The job layer must meet the same requirements; the rebuilt mockups show light and dark tones only,
in English, so long strings and other languages are checked against the catalogs at implementation.

| Requirement | Meaning for jobs |
| --- | --- |
| **Colour modes and schemes** | Every job screen, dialog and display follows the active light or dark tone, the selected colour scheme and custom palettes, and the chosen fonts. Chart series, status pills, stale and error markers take colours from semantic tokens, never fixed values |
| **Language, changed on the fly** | All labels, hover text, dialog text, status names, cache and refresh options, check results and error messages come from the i18n catalogs (`<id>.text` and `<id>.hint` keys) and refresh when the interface language changes, with no restart. The Data Navigator catalogs cover 15 locales: en, zh_Hans_CN, zh_Hant_TW, cs, fr, de, id, it, ja, ko, pl, pt_BR, ru, es, sv. New job strings are added to all of them; a missing string falls back to English and is reported (unverified 2026-12-06: catalogs not inspected) |
| **Not translated** | Database identifiers, stored values, stored comments, connection and datasource names, and the author's own titles and descriptions |
| **Stored values stay canonical** | A status is stored as one value (WIP, DRAFT, PENDING, APPROVED) and only its label is localised; the SBN never holds a translated label |
| **Dates, numbers, time zones** | Timestamps, numbers and durations in lists, "last refresh" and "stale since" follow the user's locale; schedules store a time zone and show it; display number and date formats follow the display's own format settings, then the locale |
| **Zoom and density** | Per-area zoom (70 to 160 percent) and panel gap (0 to 24 px) apply to every job surface |
| **Accessibility** | Every icon-only button has an `aria-label` and the same keyboard path as its menu action; status and stale markers never rely on colour alone; high-contrast and reduced-motion settings are honoured |
| **Right-to-left** | Not verified in either donor product, so not claimed. Layout uses logical (start and end) properties so a right-to-left language can be tested later |
| **Display surfaces** | A dashboard display respects the SBN view surfaces (dynamic and the TV presets) and the scheme in force; a wall display can fix its tone and language independently of the operator's |
| **Authored content language** | Alpha: a job's own text (titles, descriptions, card text) is single-language, with a `language` property on the job. Metabase's content translation is enterprise-only and excluded |

## 12. What this replaces in earlier decisions

| Earlier decision (AGENTS.md) | Effect |
| --- | --- |
| Questions and dashboards are separate designs; a dashboard references questions by design ID | Replaced: everything is in a job. **2026-12-02:** the earlier designer, the BI Library and BI Jobs become one Analytics module (`docs/ANALYTICS_MODULE.md`), which carries the parity matrix of every earlier feature |
| Version status Draft / In-progress / In-review / Accepted | Job status is WIP / DRAFT / PENDING / APPROVED; see Q-A for the relationship to SBN's four statuses |
| BI result sets in a separate Firebird database | Consistent: that is the local Analytics database (file `bi_local.fdb`, name kept) |
| One SBsql-shaped query model for questions and the visual SQL builder | Kept as the way a datasource query is written and translated per engine |
| No BI write-back in the first release; imported monitoring cards are static | Unchanged |
| Subscriptions, embeds and dashboard-server publication are separate reviewed switches | Unchanged; they attach to displays |
| Secrets never in SBN text | Unchanged and extended to the Common Store |

## 13. Phasing and implementation status

Implementation began 2026-12-01 after approval. Status by phase (update as work lands):

| Phase | Status |
| --- | --- |
| 2. Storage | **Done**: `bi_jobs/` package; tables `cde_bi_job`, `cde_bi_job_connection`, `cde_bi_job_deprecation` (migration `cde_bi_jobs_v1`, schema 62, applied to the demo store); local Analytics database `bi_local.fdb` (`local_store.py`) |
| 3. Connections and datasources | Backend **done**: datasource and cache validation, type map, SQL builder and per-engine catalog queries (PostgreSQL, MySQL, MariaDB, Firebird, SQLite, DuckDB, checked on the live demo engines), remote reader with windowed paging, workspace actions `bi_job_catalog`, `bi_job_columns`, `bi_job_preview`, `bi_job_refresh`, and the routes under `/cdeadmin/api/bi/jobs` (jobs, connections, datasources, displays, run-as, status, revision, type, project, deprecation, cache status, refresh, rows, write). Verified end to end in the demo app: PostgreSQL to the local Firebird Analytics database. A connection must be open (verified) first. **Connection picker, datasource dialog (all seven tabs: Source, Columns, Filter & sort, Account, Mode & cache, Refresh, Security) and live preview done** in the new BI Jobs app (`cdeadmin_ui/modules/bi_jobs/`), checked in the demo app against PostgreSQL: catalog, preview, save, and Refresh now into the local cache. The picker lists the Data Navigator's open connections; checked with none open (a saved connection shows as not connected), not yet with one open Pulls of a SELECTable procedure work on PostgreSQL and Firebird only |
| 4. Jobs | Job service done (`service.py`: lifecycle, status workflow, revisions, deprecation, run-as, project link); **BI Jobs app with a type-grouped job list, job view, new and delete job and the status dialog (checks, move, new revision) done; the job navigator now uses the Data Navigator's own row component (circled toggles, branch guides, same styles); conversion of existing questions and dashboards: not started when this row was written; built since, `bi_jobs/legacy_convert.py`, commit `f488b4aa8` (2026-12-06 refresh)** |
| 5. Cache engine | Engine done and tested on Firebird (`cache_engine.py`: replace and keyed refresh, snapshots, retention, size, first pull, drift, redaction, stale marker, failure policy, local tables, overlay edits); **interval and cron-schedule refresh done** (`scheduler.py`: an in-process runner while the application is open, retry with back-off, quiet skip when a connection is not open; checked live on the SQLite demo connection); **server-event refresh done for Firebird** (`event_watcher.py`: while the application is open, one native subscription per cached datasource listens, over the owner's open connection and its registered database, for the event names of its `event` triggers; a rise in a count refreshes the cache; starting a subscription and a rolled-back `POST_EVENT` refresh nothing; a burst refreshes once per 5 seconds; a lost subscription is restarted and refreshes once to catch up, because event counts are not durable history; a datasource that loses its trigger is unsubscribed; an event trigger on a connection that is not Firebird, or has no registered database, is refused when the datasource is saved; tested with fakes and once against a real embedded Firebird database; not yet checked through the whole application with a registered Firebird endpoint); Kafka ingestion not started (beta). The inherited PostgreSQL connection depends on the web session, so a background refresh cannot use it yet (unverified 2026-12-06: `_bi_job_run` in `workspace/service.py` and `scheduler.py` were read, the limit was not traced); provider endpoints that return rows (SQLite, MariaDB, MySQL, Firebird) can; **DuckDB could not at that time (built since: `_bi_job_run` in `workspace/service.py` reads the paged columnar results, `tools/tests/test_bi_duckdb_reader.py`, commit `eb7326642`; 2026-12-06 refresh)**: its results are columnar, the BI reader got no rows from them (an empty catalog, then "no columns"), and it now says so (found 2026-12-02 when seeding the review demo; the earlier claim here was never checked live). **Fixed 2026-12-02**: the remote reader treated a window with fewer rows than asked for as the end of the table, but the result boundary cuts windows short (5000 asked, 44 returned), so every cache of more than one result page was silently truncated (300 rows cached as 44); only an empty window ends the table now |
| 6. Displays | **First slice done**: a display binds one datasource to a table, chart or KPI with an X and Y column mapping (`bi_jobs/display.py`, `DisplayDialog`, `DisplayView`, TiB Displays tab); the server turns the datasource's rows into an SBN document and the shared SBN viewer draws it (checked live: a bar chart from the demo SQLite cache). Limits of this slice: one datasource per display, grouping by one column with count/sum/avg/min/max (typed `aggregate`, computed on the server before drawing), the viewer's card draws the first 24 rows, and only the X and Y mapping; **Dashboards (first slice)**: a job holds dashboards that lay out several of its displays in 1 to 4 columns, with column filters (a dropdown of the column's distinct values, applied on the server to each display whose datasource has that column; checked live). **Superset import (first slice)**: an Apache Superset export ZIP (YAML, read with PyYAML `safe_load`) is checked, then imported additively into a job: datasets become cached datasources, charts become displays (table, pivot, bar, line, area, scatter, pie, KPI, gauge, funnel, histogram) with one grouping and one metric, dashboards keep chart order, column count and select filters; everything else is listed in a loss report (levels: not imported, left out, note) and connection details inside the file are never read. Checked live through the dialog on the demo. **Metabase import (first slice)**: both the serialization export ZIP and API JSON (numbered tables and fields resolved through `/api/database/<id>/metadata`) are read, in the staged and the older query form; one table, one grouping and one aggregation (count/sum/avg/min/max, also over the whole table for a scalar) become a display, dashboards keep card order, row layout and equality filters; everything else is in the same loss report. Checked against Metabase's own serialization baseline (45 questions and 7 dashboards read, 34 displays and 5 dashboards produced; unverified 2026-12-06, no baseline fixture found) and live in the demo. **Superset export (first slice)**: the job is written as a Superset bundle (databases with placeholder addresses and no credentials, datasets with a count metric, charts with grouping and metric, dashboards with layout and select filters, stable UUIDs); display types Superset lacks, local datasources and the like are in the report. Round-trip tested (export then import gives the same datasources, displays, grouping and dashboard) and checked live through the Export dashboards dialog. **Metabase export (first slice)**: the serialization layout (databases, tables and fields by name; one collection with cards and dashboards; older query form with name-path field references; no connection details; stable 21-character entity ids), same loss report, round-trip tested and checked live. Neither export has been loaded into a running Superset or Metabase yet. **Conversion of the earlier BI module (first slice)**: a project's questions and dashboards are copied into a job through the connection you choose (structured questions over one table with one grouping and one measure become cached datasources and displays; dashboards keep card order, rows and equality filters; a card drawing a question differently gets its own display); saved-SQL questions, joins, filters, windows, parameters, text and metric-panel cards, links, alerts, subscriptions and embeds are listed in the report and the earlier designs stay untouched. Checked live on the demo's own `analytics` project (4 tables, 6 displays and 1 dashboard; three of the four tables refreshed on the SQLite demo connection, the fourth does not exist there). **Joined datasources (first slice)**: a datasource of mode `joined` is derived from cached or local datasources of the job and computed in the local Analytics database as generated, quoted FirebirdSQL (`join_engine.py`; one place to change for SBsql); the join builder dialog follows mockup 23 (left, type, right, matching columns, declared cardinality, output columns, generated SQL). Live inputs, joins of joins, inputs with row or column security and hidden or redacted output columns are refused; local edits of an input and repeated right-side keys (fan-out) are reported as warnings with the rows. The model and engine accept up to four joins; the dialog builds one. Checked live on the demo (work orders joined to assets, a grouped display over the join, editing and removal guards). **Cross-filtering (first slice)**: a click on a bar, point, slice or row of a dashboard card filters the other cards by that value (default, as decided 2026-11-10), only highlights it, or does nothing, chosen per display (`click`); the clicked card keeps its mark at full strength and dims the rest; chips under the filter bar remove one filter, Clear removes all. The shared SBN viewer gained an optional `onSelectMark`/`selectedMark` pair (no effect unless a host passes it) and the server tells the host which column a card's marks stand for. Checked live on the demo. **Drill-through (first slice)**: every dashboard card has Show rows, which opens the ungrouped rows under the card (read-only, up to 1000) under the full active context: the dashboard's filters, every cross filter including the card's own, and its highlighted mark; filters that name no column of the datasource are listed as not carried over. Checked live on the demo. **Job file (first slice)**: a job is exported as an SBN text file (`job_ddn.py`; `data` declarations of each datasource's columns plus one companion record with the whole job definition, the same envelope pattern the earlier BI designs use) and a job file is imported into a job through the same Import dialog (additive, names made distinct and every reference following the new names; a datasource keeps a connection of the target job that has the same label and engine, any other reads through the connection you choose; the job stays at its own status). The file never holds credentials, server or account details, service-account references, row or column policies, cache contents or runtime state. **Approval record**: approving a job records who (the sign-in name), when and an optional comment with the job; the status line shows it, the job file carries it for an approved job, a new revision starts without it, and importing a file never approves anything (a job approved before this record existed says so). **Git history (first slice)**: a job's SBN file is committed to a repository at `jobs/<job id>.sbnd` (a stable path whatever the job is renamed), on a status change when switched on and on request, with the job's status, revision and approver as commit trailers; the history dialog lists a job's commits. Settings exist at three scopes (application default, project setting, project override; most specific wins per key, no per-job scope; table `cde_bi_git_setting`, migration `cde_bi_jobs_v2`, schema 63) and Git is off until an administrator turns it on. A job with no repository set uses one the product keeps itself: one per project, or a personal one for a job without a project. Everything is local: only an allow-list of local `git` subcommands runs (never push, pull, fetch or clone), hooks are off, only the job's own file is ever committed, and a failed commit is reported on screen without undoing the status change. Checked live (manual and automatic commits, history, the failure warning). **Remote repositories (first slice)**: a user can Clone a repository into a new or empty folder, and Pull (fast-forward only) and Push (never forced, one branch) a job's repository to its Remote, each only when asked; the automatic commit on a status change never pushes. The remote is an `https://` address or the full path of a repository folder; every other transport (`ssh`, `git`, `file`, `ext::`, plain `http`) and any address carrying a user or password is refused. Remote operations apply only to a repository folder the user configured: the repositories ScratchBird Studio keeps itself stay on this machine. Git credentials are the user's own, one per host, encrypted with the key derived from the user's unlocked configuration vault (table `cde_bi_git_credential`, migration `cde_bi_jobs_v3`, schema 64), never returned by any API, never in a job file, a repository or a command line: they reach Git only as prompt answers from a throw-away helper that answers for the one expected host, with the user's and the system's Git configuration ignored. Checked live against a repository on disk (clone, push, pull, a colleague's commit, a diverged history refused both ways, no plaintext secret in any file). **Project attachment (first slice)**: a job is attached to, or detached from, a project in the Project dialog, which offers only the projects the user may add to (editor access or more); the server checks that again, so an unknown project, one the user cannot add to, or a malformed key is refused (403 or 400) and nothing changes. A job that loses its project access stops using the project's repository and Git settings (its Git operations are refused until it is detached or access returns; a status change still goes through and reports the Git problem). A project reads only the identity and status of the user's jobs attached to it (`GET /by-project/<project>`: name, type, status, revision, approval, frozen, deprecated, run-as mode), never their content; sharing jobs between users waits for the Common Store (beta). Credentials saved for Git are now sealed with a check value before they are encrypted, because the product's own encryption (AES CFB8) does not detect a wrong key or a damaged value. **Restore from history**: each commit in a job's history can be brought back as a NEW job (name plus the commit id, status WIP, the same connections, content read through the ordinary job-file import); the job itself is never changed and an approved job stays frozen; only a commit that changed that job's file can be read, and a restore that cannot be done leaves no job behind. **Not done in Git**: a real `https` login was not exercised (no server; the path is unit-tested by capturing what reaches Git), SSH keys, saved credentials on Windows (the prompt helper is a shell script), creating a repository at a folder the user names, and the other modules' components in the same repository. **Project Git settings (first slice)**: the Project Git settings dialog (Git group) edits a project's two scopes with a per-setting Inherit control (a key not set follows the scope below it); the project setting needs manager access to the project, the project override and the repository folder (a path on the server's disk) are for an administrator (an assumption of this slice; the specification names the scopes and their precedence but not who edits each). Checked live on the demo's `analytics` project; the refusals are covered by the service test, not checked in the dialog. **Gaps recorded**: the display views and dashboard document are in the companion record, not yet as SBN `view` and `document` blocks (that needs the dialect expansion in the SBN change request); git commit-on-status-change is not wired (stale: `service.py` line 530 calls `_auto_commit` on a status change; 2026-12-06 refresh). Checked live (export, then import into a second job: identical datasources including the join, displays, dashboard and filter). **Fixed on the way**: two refreshes of the same cache at once (a manual refresh over the scheduler's) both failed on the cache table; refreshes of one cache now wait for each other. **Display options (first slice)**: typed, never free text: `sort` (largest, smallest, A to Z, Z to A), `top_n` (1 to 500, taken after sorting and before the card's own row limit, so it is the true top), `number_format` (decimals 0 to 6, prefix, suffix, short form, percent), `show_values` and one `color` (a hex colour); only what differs from the defaults is stored, and unknown options are refused. Sorting and top N are applied on the server; the other three reach the shared SBN chart card as its settings, and a card with none draws exactly as before. The display dialog has the controls; the job file carries the options. **Options in Superset and Metabase** (`option_map.py`, read from the two tools' own shapes): Superset's value labels (`show_value`), number format (the d3 formats `,d`, `,.Nf`, `$,.2f`, `.N%`, `.Ns`) and x-axis sort (`x_axis_sort`, `x_axis_sort_asc`) and Metabase's value labels (`graph.show_values`), series colour, per-column number format (`number_style`, `decimals`, `prefix`, `suffix`, `currency`, compact scalars) and `order-by` are read on import and written on export; a row limit on a chart sorted by its metric becomes the top N of the groups; both tools show no value labels unless asked, so an import without the setting turns them off; formats with no equivalent (significant digits, scientific, SI prefixes are only approximated) and the parts a d3 string cannot say (text around the number, a single colour) are named in the report. Checked against Metabase's own serialization baseline (12 of 34 displays now carry options). Checked live (set through the dialog and redrawn at once, including after a fresh load). **Conditional formatting (first slice)**: a table or pivot display takes up to 20 typed rules (`options.conditional_formatting`: column, operator, value, second value for between, hex colour, whole row). Operators: greater, at least, less, at most, is, is not, between, contains, starts with, ends with, is empty, is not empty; numbers compare as numbers, text without case; the first rule that holds for a cell decides its colour; a rule naming a column the table does not show is ignored. The server evaluates the rules after sorting and top N and sends per-cell fills; a table display is now drawn by the shared SBN viewer as a grid of all its columns (it was a two-column chart card), with number-format applied to numeric cells, readable text on any fill and clickable rows for cross-filtering. Mapped from and to Metabase `table.column_formatting` (single rules; colour ranges, other operators and non-hex colours are named in the report; between has no single-rule form there) and Superset `conditional_formatting` (numeric operators and the between range; text rules cannot be exported; colouring the text instead of the cell is imported as a cell colour and noted). Checked live (cell fills, a dark whole-row rule with white text). **Axis titles (first slice)**: bar, row, line, area, combo, waterfall and scatter displays take `x_title` (under the chart) and `y_title` (beside it), single lines of up to 80 characters, drawn by the shared chart card and carried to and from Superset (`x_axis_title`, `y_axis_title`) and Metabase (`graph.x_axis.title_text`, `graph.y_axis.title_text`). Checked live. **Value scale and goal line (first slice)**: the same chart types take `y_min` (default 0), `y_max` (default the largest value; `y_min` must be below it) and one `goal` (number plus optional label) drawn as a dashed line on the scale; Metabase `graph.y_axis.min/max/auto_range` and `graph.show_goal/goal_value/goal_label` and Superset `y_axis_bounds` are carried (Superset goals are annotation layers and are named in the export report). A log or other non-linear scale, a second axis and per-series scales are not done. Checked live. **Several series and legends (first slice)**: a summary display of a bar, line or area chart can name a second grouping column (`aggregate.series_by`, which needs a different `group_by`); each category is reduced once per series. The card is given category totals as its rows (so sort, top N, cross-filter clicks and drill-through work on the categories as before; for avg, min and max, which do not add up, the category value is the largest series value and stacking is forced to side by side) and the series apart in its settings (the 8 largest series, up to 12 categories; the number cut is recorded). Bars are `stacked` (default, not stored), `grouped` or `percent`; line and area draw one line per series; a legend row of swatches is on by default (`legend: false` hides it). Metabase second breakout and `stackable.stack_type` and Superset second `groupby`, `stack` and `show_legend` are read and written (Metabase legend hiding is not exported; key names written from knowledge of both tools, not yet loaded into either). Checked live (stacked 2:1:1, 100% equal heights, side by side, legend hidden). Not done: several measures in one display, a combo of bars and lines, a second axis, per-series colours and legend position. **Not started when written (stacking and several series, goal lines and legends are built above and in `display.py`; 2026-12-06 refresh): stacking and several series, goal lines, legends, the remaining option families, the remaining Superset/Metabase option families, drill-through (stale: built, see Drill-through above; `DrillDialog.jsx`, `MAX_DRILL_ROWS`; 2026-12-06 second pass), **cross-datasource joins beyond one join of two inputs in the dialog** |
| 7. Kafka forms | Not started; partial since: a Kafka refresh trigger with a topic exists (`DatasourceDialog.jsx`, `datasource.py` `TRIGGER_KINDS`); the group, offsets, format, schema and mapping forms were not found (2026-12-06 refresh) |
| 8. Git, SBN import/export, project attachment | SBN import/export, Git history and project attachment first slices done (see 6) |
| 9. Beta items | Not in this stage |

**Review demo.** `bash tools/development/demo.sh seed-bi [--mode web] [--rebuild]` stops the demo application, adds a review set of BI jobs and starts it again (`tools/development/seed_bi_jobs.py`; the demo state directory only, never a real configuration; jobs that exist are left alone, `--rebuild` recreates the ones that are not approved). It adds `bi_sales` (300 rows) and `bi_products` to the untracked demonstration SQLite file and creates: *Sales analysis* (WIP: every chart type and display option, two dashboards with filters, a cached/local/joined mix, interval, schedule, manual and Kafka triggers, a local editable table), *Field service overview* (DRAFT), *Quarterly review* (PENDING), and *Executive KPIs* (approved, then replaced by a newer approved revision, so the first shows as deprecated), all attached to the `analytics` project, with Git history switched on over a repository folder and a bare remote under `.devstate/demo/bi-git` (a local path; nothing reaches a network). The join of two connections is a join of two SQLite tables because of the DuckDB limit above. Server-event refresh, a registered Firebird endpoint, and Common Store types are not in the demo.

Original proposed order:

1. Approve this specification; mock-ups of each dialog and navigator.
2. Local Analytics database and configuration-store tables for jobs, connections, datasources and cache settings.
3. Connection picker (open connections) and datasource dialog with live preview. Closes QA items U1-U3.
4. Job model, type-grouped navigator, status fields (local only); convert the existing questions and dashboards.
5. Cache engine: structure creation, pushdown pull, refresh by interval, schedule and server event, retention, size
   limit, history, sharing, local cross-connection joins.
6. Display designer: Metabase/Superset option set on the shared SBN libraries.
7. Kafka structures and forms for alpha review.
8. Git history; SBN import and export; project attachment.
9. Beta: Common Store, sharing, Kafka ingestion, SBsql, and **replication into the cache** for specific engines.

## 14. Decisions recorded (owner, 2026-12-01)

| Ref | Decision |
| --- | --- |
| Q-A to Q-L | As in draft 3: statuses; policy from the Common Store setup; service accounts; refresh while the app is open; shared cache identity; design in SBN and runtime outside; everything Metabase and Superset support; convert existing content; cross-connection joins local as FirebirdSQL; snapshot history; project reads status, last run, last refresh |
| Q1 | The Type is the top level of the navigator, with collections nested inside it |
| Q2 | An approved job is never returned. A new copy or revision goes through the process; the old one becomes DEPRECATED in the project, with a pointer to its replacement or to Archive. The SBN keeps only the current display status; git holds history |
| Q3 | WIP is stored as SBN Draft, DRAFT as SBN In-progress; the interface shows WIP and DRAFT |
| Q5 | Row, column and Domain-level security is in; SBsql supports it. **Owner, 2026-12-02: enforcement waits for SBsql.** The alpha does not filter rows or columns in ScratchBird Studio's own code (the local cache is Firebird, which has no such security, and an application filter would not stop a reader of the cache file or a path that bypasses it). A datasource keeps the names of policies it references (`security.policies`), a joined datasource refuses inputs that carry them, and the job file never holds them. Do not build an application-level stand-in without a new owner decision |
| Q6 | Both Metabase formats (serialization bundles and API JSON), and Superset's ZIP of YAML |
| Q7 | The Superset extras are in, except free CSS |
| Q8 | The data movement and migration module is separate; BI manages only its cache |
| Q9 | No per-job git override: a project keeps all its components together in one repository |
| Q10 | SBN requests are written to a directory outside this repository and the SBN directories; the owner passes them to the SBN agents |
| Q11 | New mockups drawn: `docs/en_US/design_assets/analytics/15` to `23` (see section 16) |

## 15. Resolved and open questions

Resolved (owner, 2026-12-01):

| Ref | Decision |
| --- | --- |
| N1 | **Write-back is in, to the local Analytics database only.** A datasource can be **cache-only** (a local lookup table with no remote source) and editable, and a cache may be written to. Writes **never go to the originating remote database**: I had proposed that and the owner did not expect it, so it stays out. Off by default; every write action is declared and reviewed |
| N2 | A new revision of an approved job starts at **WIP** |
| N3 | On approval of a revision the project proposes deprecating the old job and an authorised user confirms; subscriptions, embeds, alerts and project links then move to the replacement |
| N4 | Security rules are named policies in the policy store (Common Store, or the configuration store when local), referenced by datasources; user attributes come from the security setup; a shared cache is shareable only between viewers covered by the same policies |
| N5 | A job with no project gets a personal default project and repository, created on first use |
| N6 | Replication into the cache is **later** (beta) |
| N7 | There are no sample exports. They are created from the local clones of Metabase and Superset (`~/Sandbox/donor_release_acquisition/metabase` and `/superset`): run each product, build sample content, export it, and keep the files as test fixtures |
| N8 | **Match the Data Navigator**: toolbar buttons are icon-only (hover text names the action) in captioned group boxes; the BI navigator has the same toolbar row, breadcrumb arrows, circled toggles, tree lines and full-width selection. The mockup kit now follows this and every page was rebuilt. In the application the BI navigator uses the **same tree component** as the Data Navigator, not a copy |

Resolved (owner, 2026-12-01, second round):

| Ref | Decision |
| --- | --- |
| N9 | Writes to a cache that has a remote source are allowed only when it refreshes **by key**. Local edits are kept as an overlay merged on read, marked "locally edited", and survive refreshes; a full-replace refresh is refused while overlay edits exist. Cache-only datasources have no such limit |
| N10 | A Metabase action that writes to the original database is imported **disabled**, with a loss-report line, and the user is offered a retarget to a cache-only datasource |
| N11 | A job's own text is **single-language** in the alpha, with a `language` property on the job |
| N12 | The mockup kit has a language switch: every page has an EN / FR chip and French copies in `design_assets/analytics/fr/` (built by `build_fr.py` from `mockup_fr.py`) |

Open: none. Remaining before approval is your review of the mockups in both languages (section 16), then the fixtures
plan below.

Findings from the French review (apply when building the forms): stack radio options vertically instead of one wrapped
line (the Mode field on the cache tab); let status pills and the status bar wrap or truncate with a tooltip; allow
labels about 30 percent longer than English; keep fixed-width columns for statuses wide enough for "EN ATTENTE" and
"APPROUVÉ".

### Import and export fixtures (from N7)

1. Start Metabase and Superset from the local clones (Docker or source) against throwaway databases, using the BI
   samples' demo data.
2. Build matching sample content in each: questions of every chart type, a dashboard with filters, tabs, cross-filter
   and drill, a model, a metric, an alert and a subscription.
3. Export: Superset ZIP of YAML; Metabase serialization bundle (the clone's own serialization code, as the paid
   edition's exporter is not in the open build) and Metabase API JSON.
4. Keep the exports under `tools/tests/fixtures/bi_interchange/` with a README naming product, version and source
   commit; write the converters against them and report what each fixture loses.

*Status, 2026-12-06: that directory does not exist; the converters are tested (`test_bi_*_import.py`, `test_bi_*_export.py`) but no fixture set with a README was found, and the "serialization baseline" figures in section 13 are unverified 2026-12-06 (no baseline file found under `tools/tests/fixtures`).*

## 16. Mockups

Drawn in the approved kit, `docs/en_US/design_assets/analytics/` (open `index.html`; rebuild with `build_job_mockups.py`):

| Page | Shows |
| --- | --- |
| `15-job-library.html` | Types as groups, job list with status and project, job properties |
| `16-job-status.html`, `16b-job-deprecate.html` | Status move with checks and the revision rule; deprecation recorded in the project |
| `17-connections.html` | Choosing among the open Data Navigator connections |
| `18-datasource-source.html` | Connection, table, view or procedure, preview |
| `19-datasource-cache.html` | Live or cached, sharing, retention, size, history, local structure, drift |
| `20-datasource-refresh.html` | Interval, schedule, server event, Kafka, manual; failure policy |
| `21-datasource-account.html` | Current user or service account; row and column rules |
| `22-kafka-datasource.html` | Kafka source form (alpha form only) |
| `23-join-builder.html` | Cross-connection join run locally as FirebirdSQL |
