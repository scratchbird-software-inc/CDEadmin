# Query Tool versus Data Navigator SQL Editor: feature diff

Date: 2026-12-15. Supports removal gate G-3 in `docs/en_US/ui_standard.rst` and decision D1 in `docs/UI_NORMALIZATION_REPORT.md`. Analysis only; nothing changed.

## Method and limits

- **Legacy side:** the inherited Query Tool's own source, `web/pgadmin/tools/sqleditor/static/js/components/` (`MainToolBar`, `QueryHistory`, `Notifications`, `Messages`, `NLQChatPanel`, `GraphVisualiser`, `GeometryViewer`, `SourceValidation`, `StatusBar`, `ConnectionBar`, `ResultSetToolbar`), `web/pgadmin/static/js/Explain/`, and `utils/query_tool_preferences.py`.
- **New side:** `web/pgadmin/static/js/cdeadmin_ui/surfaces/SqlEditorSurface.jsx` (menus, ribbon, drawers), `SqlPostgresDiagnostics.jsx`, `editors/`, and `docs/en_US/data_navigator_surfaces.rst`.
- This is a **static code comparison**. I did not run both editors side by side. The browser session I had was left in a state I could not use for a clean SQL Editor capture, so nothing here is observed behaviour. A cell marked Absent means I searched the new surface and its editor components and found nothing; a cell marked Present means a label or handler exists, not that it works on PostgreSQL. Each row needs a live check before G-3 can close.
- Status key: **Present** (same capability found), **Partial** (some of it), **Absent** (not found), **Better** (new surface does more), **Check** (could not tell from code).

## 1. Execution and transactions

| Legacy capability | New SQL Editor | Status |
|---|---|---|
| Execute query, Execute script, Cancel query | Execute Statement (F9), Execute Script (F5), cancel | Present |
| Execute options menu | Parameters..., prepare statement, per-engine run entries | Partial |
| Commit, Rollback, Autocommit toggle | Commit Transaction, Rollback Transaction, Auto-Commit | Present |
| Auto rollback on error | no such option found | Absent |
| Start/Prepare/Recover transaction | Start Transaction..., Prepare Transaction..., Recover Prepared Transaction... | Better |
| Use server cursor | no server-cursor option found in the surface (the Browse data backend does use one) | Absent |
| Rows per fetch: 100, 500, 1000, No limit | Fetch Limits... / Page & Fetch Limits... (page size) | Partial: dialog, no quick choices |
| Unsaved-changes and close prompts | uncommitted-work prompt and modal close guard | Present |
| Check SQL source without executing | "Validate Editor SQL Without Execution" in the PostgreSQL diagnostics dialog | Present, reached through a dialog, not a toolbar button |
| Clear query | not seen as a command | Check |

## 2. Explain and plans

| Legacy capability | New SQL Editor | Status |
|---|---|---|
| Explain, Explain Analyze | "Explain / Plan"; "Run EXPLAIN ANALYZE / GENERIC_PLAN..." with a confirmation dialog | Present |
| Explain options: Verbose, Costs, Timing, Summary, Buffers, WAL, Settings, Memory, Serialize, Generic plan | dialog offers BUFFERS, WAL, SETTINGS, GENERIC_PLAN only | Partial: Verbose, Costs, Timing, Summary, Memory, Serialize missing |
| Graphical plan, Analysis tab, Statistics tab, AI insights | PostgreSQL plan shown as plain text (`plan_text`). A plan graph exists for MySQL and MariaDB only (`SqlMySQLPlanGraphView`) | Absent for PostgreSQL |
| Explain settings persisted | no | Absent |

## 3. Editor behaviour

Both surfaces use the same CodeMirror component (`components/ReactCodeMirror`), so find/replace, indent and the standard key bindings should be shared. I confirmed only that Toggle Comment is wired there.

| Legacy capability | New SQL Editor | Status |
|---|---|---|
| Find, Replace, Indent/Unindent, Toggle Comment | shared editor component | Check |
| Go to line/column | not found | Absent |
| Toggle case of selected text | not found | Check |
| Format SQL | Format SQL | Present |
| Autocomplete | engine completion modules (`postgresqlCompletion.js`, `nativeCompletion.js`) | Present, Check quality |
| Open file, Save file, Save As | Open .sql File..., Save Quick Query / File... | Present |
| Open in a new tab | Rename Tab (F2) exists; no "new query tool tab" command found | Check |
| Macros (user-defined keystroke SQL, manage macros) | not found. Quick Queries and Tagged Snippets are the nearest feature | Partial: different feature, no macro management |
| Scratch Pad | not found | Absent |
| Keyboard shortcut preferences (about 73 query-tool preferences) | no equivalent preference set found | Absent |

## 4. Results

| Legacy capability | New SQL Editor | Status |
|---|---|---|
| Data Output grid with paging, row selection | shared grid with paging and selection | Present |
| Edit rows, add, delete, paste, save data changes | Insert, Duplicate, Delete Row, staged SQL, commit/rollback | Present, Better (staged SQL review) |
| Copy, copy with headers, copy options, paste | Copy Result Selection; Copy as TSV, CSV, JSON, SQL INSERT, SQL UPDATE | Better |
| Save results to file | Result Export (CSV, XLSX, ODS, PDF) | Better |
| Sort/Filter dialog, filter/exclude by selection, remove sort/filter | Filter Builder, column Filter Options, Clear All Filters & Sorts. "Exclude by selection" not found | Partial |
| Graph Visualiser (bar, line, pie, stacked) | none in the editor | Absent (BI module has charts; no hand-off from a result) |
| Geometry viewer (maps, EPSG projections) | none for PostgreSQL. MySQL has a spatial staging tool | Absent for PostgreSQL |
| JSON cell editor | cell value drawer; JSON editor not confirmed | Check |
| Multiple result sets | result-set selector | Present |
| Messages panel | Messages view | Present |
| Notifications panel (LISTEN/NOTIFY: event, payload, process id) | not found | Absent |
| Query History: persisted, grouped by day, duration, rows affected, copy to editor, remove, remove all, "show internal queries" toggle | drawer titled "Current Session SQL History" with Replace Editor and Insert. Persistence, duration, rows affected, remove and day grouping not found. A "suppress from persistent history" option exists, so persistent history exists somewhere | Partial |
| AI Assistant (natural-language to SQL, insert at cursor) | none in the SQL Editor. Optional AI is planned for BI | Absent |

## 5. Window chrome

| Legacy capability | New SQL Editor | Status |
|---|---|---|
| Connection bar: choose server and database, new connection, new query tool for this connection | "Connection Details..." only; no switch or new-connection control found | Absent or Check |
| Status bar: cursor position, EOL (LF/CRLF), query time, row count | not found as a status bar | Check |
| Layout reset | layout templates, Save Layout for This Object | Better |

## 6. What the new SQL Editor has that the Query Tool lacks

Visual Builder and inspector (shared query model); two display areas and five presentation modes; bookmarks and record navigation; tagged snippets with shortcuts and Quick Queries; saved query-plus-layout items; layout templates; query parameters (`:name`, `?`, `%s`); column profile and distinct values; field type defaults; per-column display settings; Metadata and Information views of the object; script statement summary; profiling and statistics; prepared-statement inspection; handoff to BI query datasources; one chrome shared with the Data Viewer.

## 7. Defects and standard violations found while reading

1. `SqlEditorSurface.jsx` hard-codes engine names in user-visible labels: "Run MySQL EXPLAIN ANALYZE...", "MariaDB Session Variables...", "PostgreSQL Session Framing, Retained Catalog & Grammar...", "SQLite Session Tuning...", "DuckDB Session Settings...", "Caret (^) - Firebird PSQL", "Profile Statement (RDB$PROFILER)...". These break rule N3 of `ui_standard.rst`. They live in the surface, not in descriptors, so the lint count (which reads `tools.json` and `operations.json`) does not see them.
2. The same file has 28 engine-flag branches (`isMySQL`, `isMariaDB`, `isPostgres`, `isFirebird`, `isDuckDB`), against rule C2. It is part of the existing lint ceiling for engine branches.
3. PostgreSQL's plan view is the weakest of the engines: plain text, while MySQL and MariaDB get a graph.
4. The history drawer title says "Current Session"; the legacy history is persistent. Confirm what survives a restart before treating history as present.
5. Labels use mixed styles: "Execute Statement (F9)" puts the shortcut in the label, while `ui_standard.rst` I4 says shortcuts are shown separately.

## 8. Gap list for G-3

Needed to reach parity (or an owner decision to drop):

| # | Gap | Suggested treatment |
|---|---|---|
| 1 | Graphical plan with Analysis and Statistics for PostgreSQL | Build once as a shared plan view; MySQL/MariaDB graph should use the same component, not a second one |
| 2 | Explain options Verbose, Costs, Timing, Summary, Memory, Serialize | Add to the plan dialog, declared per engine in descriptors |
| 3 | Notifications panel (LISTEN/NOTIFY) | Declared engine tool; PostgreSQL only, hidden elsewhere |
| 4 | Persistent, filterable query history with duration and rows affected | Extend the shared history drawer; confirm what the backend stores |
| 5 | Macros | Owner decision: drop, or fold into Quick Queries with a manager |
| 6 | Scratch Pad | Owner decision: drop, or fold into snippets/saved items |
| 7 | Auto rollback on error; server cursor; rows-per-fetch quick choices | Session options in the Transaction and Fetch Limits groups |
| 8 | Graph Visualiser | Hand-off from a result set to a BI display, not a second chart component |
| 9 | Geometry viewer (PostgreSQL/PostGIS) | Shared geometry preview; MySQL spatial staging should reuse it |
| 10 | AI Assistant in the editor | Owner decision (AI is optional, bring-your-own-key, review-only per the BI direction) |
| 11 | Go to line, toggle case, Exclude by selection, keyboard shortcut preferences | Small editor/grid additions; shortcut set tied to decision D3 |
| 12 | Connection bar, status bar, new-tab commands | Chrome additions to the shared surface |
| 13 | Engine names and branches in `SqlEditorSurface.jsx` | Move to descriptors; clean labels |

## 9. Next steps

1. Verify the Present and Check rows live, on the PostgreSQL provider tree, with a recorded click-through (also serves G-5).
2. Owner rulings on gaps 5, 6 and 10 (drop or keep). These are product decisions, not engineering ones.
3. Specify gaps 1, 3, 4 and 9 in `data_navigator_surfaces.rst` before implementing, since each adds a shared component.
4. Then close G-3 in the parity matrix with the final table.

## 10. Follow-up 2026-12-15: macros, Scratch Pad and AI assistant (owner: the new interface must have all three)

Checked whether each exists in the new interface and whether old and new are duplicated.

| Feature | Legacy | New interface | Verdict |
|---|---|---|---|
| **Macros** (user keystroke bound to SQL; manage macros) | `web/pgadmin/tools/sqleditor/utils/macros.py` with the `Macros` and `UserMacros` tables; toolbar menu and manager dialog | None for SQL. `CommandRegistry.js` has a *command macro* (`cdeadmin.command-macro.v1`: up to 1000 steps of registered commands, `macroCallable` per command). It is a different concept: it runs commands, not SQL text, and has no editor, keystroke binding or storage | Old only. The new command-macro engine is a possible base, not a duplicate |
| **Scratch Pad** | one panel in `QueryToolComponent.jsx` | none | Old only |
| **AI assistant** | `pgadmin.llm` (providers anthropic, docker, ollama, openai; `llm/tools/database.py`; report generator) behind `sqleditor.nlq_chat_stream` and `NLQChatPanel` in the Query Tool | a second, separate system: `cdeadmin/ai_governance/` (about 7,800 lines: plans, approvals, vault, gateway, connectors, audit, row egress) and the `cdeadmin_ui/modules/ai` module (assistant dock, sessions, context scopes, plan and diff review, audit), launched from the shell as "AI Assistant" and permission-gated (`ai.use`). `SqlEditorSurface.jsx` has no hook into it | **Duplicated and not connected.** Two AI back ends, two provider configurations (`pgadmin.llm.providers` versus `ai_governance.providers`), two front ends. The governed system is the one the owner's BI direction describes (bring-your-own-key, draft-only, a person accepts) |

Consequences and proposed order:

1. **AI:** make the governed module the only AI. Add an "Ask AI" entry to the SQL Editor that sends the query and schema context to the module and returns a draft the user can insert or replace, with plan/diff review applying. Then retire `pgadmin.llm`, the NLQ route and `NLQChatPanel` (C5: no two implementations). Needs a decision on whether the governed module's providers cover what `llm/providers` offered (docker model runner is the one without an obvious counterpart; not checked).
2. **Macros:** specify first. Proposal: SQL macros are saved items that bind a key chord to SQL text, stored with snippets and Quick Queries (one library, three ways to invoke), with a manager in the SQL Editor's Snippets and Saved group. Migrate existing `UserMacros` rows. The command-macro engine stays separate.
3. **Scratch Pad:** specify first. Proposal: a per-session free-text pane in the SQL Editor's lower drawer, kept with the saved layout for the object; no server storage unless the owner wants it.
4. Add all three to `data_navigator_surfaces.rst` before implementation. Gaps 5, 6 and 10 in section 8 become "implement", not "decide".

Not verified: that the governed AI module works end to end on this build, and whether `ai.use` is granted in the demo.

## 11. Corrections and progress, 2026-12-15 (later)

- **Query history (superseded by the entry below):** the drawer also contained `SqlPersistentHistoryPanel`; it has been merged into the one history.
- **AI assistant:** first slice built; see `docs/AI_SQL_EDITOR_HANDOFF_DESIGN.md` section 8. Gap 10 is now "implemented, awaiting live proof".
- **Macros and Scratch Pad (gaps 5 and 6):** specified (`data_navigator_surfaces.rst` MAC and SCR rules) and implemented, with automated tests; no click-through on the demo yet.
- **Plans (gaps 1 and 2):** specified (`data_navigator_surfaces.rst` PLN rules) and implemented: shared `SqlPlanGraph`, PostgreSQL JSON plan parser with exclusive time and slowest operators, and Explain options Verbose, Costs, Timing, Summary, Memory, Serialize added to the dialog. MySQL/MariaDB moved onto the shared view. Update 2026-12-15 (G-3 surface item): `Dialogs/MySQLQueryPlan.jsx` and its spec are deleted; the provider workspace Explain tab and the MySQL workload view use `SqlMySQLPlanResult` on the shared graph. Explain settings are now remembered per person (PLN-04, host `explain_settings_read`/`explain_settings_save` in the preference store). Still open: no live-server check of a plan; the live browser gates `cdeadmin_mysql_query_plans_qualification.py` and `cdeadmin_mysql_workload_qualification.py` were re-pointed at the shared labels but not run.
- **Query history (gap 4):** checked and merged. The drawer showed a browser-memory list while the host separately saved raw SQL that the UI never read, plus a Firebird-scoped opt-in panel: three histories, one of which kept credential-bearing SQL. Now one history, the scoped store with its privacy rules (opt-in, retention, redaction, 64 KiB), extended with outcome, duration, rows and removal; HIS-01 to HIS-04. Update 2026-12-15: rows affected for DML are recorded and shown (HIS-05: summary row, Messages, history entry; zero kept, unknown absent). The provider-workspace SQL console is not retired (it is the SQL panel when no project shell exists); it now uses the shared `SqlHistoryPanel` through `SqlStoredHistory.jsx` and `FirebirdQueryHistory.jsx` is deleted. Dropped with it, pending owner confirmation: the console's Previous/Next history stepping.
- **Smaller editor gaps (gaps 7 to 12) checked:** corrections to the tables above. Go to line/column, find, replace, toggle comment and format are **present** in the shared editor (shortcut-driven; the diff said "Absent"/"Check"). The status bar is **present** (endpoint, transaction state, terminator, rows, time, line and column); only an EOL indicator is missing and has nothing true to show. Now also in the Edit menu: Find, Replace, Go to Line, Toggle Comment, Uppercase/Lowercase Selection. **Roll Back on Error** and **Rows per fetch** quick choices built (EDC-01 to EDC-03). Not built: use server cursor (the host already bounds the fetch), Notifications (needs a PostgreSQL provider listen operation), connection bar (design position: a different database is a different editor). See EDC-04.
- **Owner decisions on the remaining gaps (2026-12-15):** use server cursor dropped; connection bar confirmed as not built (a different database is a different editor); Notifications to be a separate specified item: `docs/en_US/sql_editor_notifications.rst` written (NTF-01 to NTF-13), not implemented.
- **Notifications (gap 3), 2026-12-18:** implemented from `sql_editor_notifications.rst` (NTF-01 to NTF-13): PostgreSQL provider `notifications_read`/`notifications_clear` on the retained session (bounded 500-entry buffer, handler plus non-blocking idle drain), host sub-actions, the descriptor capability `sql_notifications` (PostgreSQL only; the validator refuses it elsewhere), and the new `SqlNotificationsPanel` opened from the Snippets & Saved group and the Edit menu. Verified against live PostgreSQL 18.3 by `tools/tests/test_postgresql_notifications.py` (two sessions, commit ordering, idle receive, self-send with and without LISTEN, 7999-byte and multibyte payloads, overflow, a running statement and its cancellation unaffected, lost session, no payload in logs) and by the Jest panel spec. Not proven: the panel in a browser against a running server; by reading the code, the shell drawer tab strip does not appear to switch the surface's panel (true of every drawer view, so the action and menu entries are the way in; not tried in a browser); Roll Back on Error is not applied to panel commands (the spec was corrected); CockroachDB and YugabyteDB YSQL are not admitted.

- **Graph, Geometry and small editor commands (gaps 8, 9, 11), 2026-12-18:** specified (`data_navigator_surfaces.rst` GRV, GEO, EDC-05 to EDC-07) and built. *Graph*: right-drawer view, host action `result_chart` writes the SBN chart (`report_ddn`), the shared SBN viewer draws it; line, stacked line, bar, stacked bar and pie kept; zoom is the viewer's Fit, download is SVG (the Query Tool saved PNG); the point/line/tooltip graph preferences are not carried (SBN draws its own marks); at most 500 rows. *Geometry*: right-drawer view and cell menu item for columns a language profile declares (`result_geometry`: PostgreSQL, MySQL, MariaDB); decodes EWKB/WKB hex, WKT/EWKT, GeoJSON and base64 WKB in shared code and draws `geo.outline@1`; base maps, tile providers and EPSG selection are not carried (no network request). *Toggle Case* built. *Filter by Selection / Exclude by Selection* built in the result cell menu. *Keyboard shortcut preferences*: open decision (EDC-07), not built.
- **Gap 13, engine names and branches in the editor surface (2026-12-15):** done in the surface. `SqlEditorSurface.jsx` no longer has `isMySQL`, `isMariaDB`, `isPostgres`, `isSQLite`, `isDuckDB` or `isFirebird`; commands, capabilities and plan format are declared per profile (`language_profiles.json` `surfaces`, schema `surfaces.schema.json`, validator `validate_language_surfaces`, SRF-01 to SRF-03) and rendered by `sqlSurfaceExtensions.jsx`. The labels in the list above no longer carry an engine name or `RDB$`/`MON$`; shortcuts (F9, F5, F2) are shown beside labels, not in them. Left: the per-engine diagnostics dialogs (separate files) still title themselves with their engine, and the `Caret (^) - PSQL` choice stays (it names the language, not an engine). Not translated again: only the French catalog carries "Client SQL Dialect".

## 12. Click-through and what is still open, 2026-12-19

Live click-through on the PostgreSQL 18.7 demo (provider tree). Detail: `progress_reports/audit-2026-12-17/g3-surface.md`.

| Item | Result |
|---|---|
| Editor opens, runs statements | Confirmed |
| Edit menu entries (Notifications, Macros, Scratch Pad, Ask AI, Toggle Case, Format SQL) | Present |
| Notifications (gap 3) | Confirmed end to end: listen, send, commit, receive |
| Explain Plan (gaps 1, 2) | Confirmed after fix: PostgreSQL now gets an explicit `EXPLAIN`; test `test_postgresql_explain_plan_sends_an_explicit_explain_the_provider_accepts` |
| Graph (gap 8) | Line and bar confirmed live after fix; stacked line, stacked bar and pie checked host-side only |
| History drawer (gap 4) | Opens; opt-in and off by default; rows affected not checked |
| Geometry (gap 9) | Not checked: the demo image has no PostGIS |
| Macros, Scratch Pad, Ask AI (gaps 5, 6, 10) | Not checked |

Defects found and fixed: the interface-locale list was loaded through `languages.json`, which requirejs cannot read (the renderer hung while typing; now `i18n/languages.js`); Explain Plan returned HTTP 400; the Graph panel drew nothing because the scene engine does not draw a plain `chart.basic` document (the result now also carries a viewer document, `result_chart_viewer.sbnd`).

Owner decisions still open: SVG instead of PNG for the chart export, the 500-row chart cap, dropped graph display preferences; outline-only geometry; keyboard shortcut preferences (EDC-07, D3); which other engines declare geometry (CockroachDB, DuckDB spatial, Dolt, TiDB); whether CockroachDB and YugabyteDB YSQL are admitted for Notifications; the console's Previous/Next history stepping, dropped in the history merge.

G-3 is not closed: the unchecked rows above need a live click-through, and the decisions above need rulings.

