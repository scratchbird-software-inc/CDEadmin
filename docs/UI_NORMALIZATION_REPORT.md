# UI normalization report: PostgreSQL versus the other engines

Date: 2026-12-15. Status: analysis for an owner decision. Nothing in the product was changed for this report.

## 1. The short answer

PostgreSQL does not have one interface. It has two, and the one the demo shows by default is not the one the other engines use.

| | PostgreSQL, inherited tree (the default) | PostgreSQL, provider tree (per-server opt-in) | Every other engine |
|---|---|---|---|
| Object tree | inherited pgAdmin tree | provider tree | provider tree |
| Context menu | flat list with shortcut keys | categorised menu | categorised menu |
| Browse data | the legacy Query Tool (a SQL editor in a frame) | the Data Navigator surface (ribbon) | the Data Navigator surface (ribbon) |
| Edit / Properties | legacy tabbed dialog | family editor from the descriptors | family editor from the descriptors |
| Tools (Backup, Restore, Import/Export, Maintenance, Grant Wizard, Search, Schema Diff, Debugger, PSQL) | legacy modals and panels | the same legacy modals and panels, opened from the provider menu | operation dialogs from the descriptors, or engine-specific panels |

Where PostgreSQL is on the provider tree, its Browse data surface is identical to MySQL's, control for control (section 3). The difference you saw comes from the inherited tree, which is still the default (the parity matrix in `tools/tests/test_postgresql_provider_tree_parity_matrix.py` keeps it that way until its conditions close, G3).

Two further things matter for the decision:

- The unified design already says the provider menu "becomes the standard for every node on every engine, including PostgreSQL" (`docs/en_US/ui_unified_design.rst`, Section 7). So the direction for menus is decided. What is open is the quality of the individual surfaces and forms.
- The unified surfaces are not uniform either. Tools, menu labels and engine panels vary a great deal from one engine to the next (sections 5 to 7).

## 2. Method and what this does not cover

- Descriptors: every engine's `ui_descriptors/<engine>/` folder was read by script (kinds, forms, fields per tab, recorded gaps, operations by menu category, tools and menu entries, navigator groups).
- Live captures, 2026-12-15, on the running demo, taken from the page's DOM (the screenshot tool times out on this browser, so nothing here was judged by sight): PostgreSQL inherited tree, PostgreSQL provider tree, and MySQL provider tree. Captured items: tabs, ribbon groups and buttons, menu items, dialog titles, alerts.
- Not covered: MariaDB, Firebird, SQLite, DuckDB and the parity engines were compared from descriptors only, not captured live. Visual matters (density, spacing, alignment, drawer widths, colour) were not assessed. Closed-source (EDB) and post-beta items are out of scope.
- Raw material is under `/home/dcalford/SandBox/temp-workarea/uireport/` (tools matrix, forms matrix, operations and navigator matrix, recorded gaps, MySQL capture).

## 3. Browse data

Three variants exist.

**A. Inherited PostgreSQL: legacy Query Tool.** A frame holding a SQL editor. Observed controls:

- Toolbar: Open File, Open in a new tab, Save File, File, Edit, Cancel query, Execute script, Execute query, Execute options, Explain, Explain Analyze, Explain Settings, Check SQL source without executing, Commit, Rollback, Macros, Help, a "Rows per fetch" box, find (Match case, Use regex, Previous, Next).
- Panels (tabs): Query, Query History, Scratch Pad, Notifications, Messages, Data Output.
- Browse data here is "a SQL editor holding a SELECT", so the user sees an editor first and a grid second. The grid has no row navigation, forms, display areas, bookmarks or formatting.

**B. Provider tree, all engines: Data Navigator surface.** Observed on both PostgreSQL (`assets`) and MySQL (`work_orders`); the two captures are identical.

- Tab bar: `Data`, `Format & Layout`, `Transfer & SQL`.
- Data ribbon groups: Workspace & Panels (Data, Metrics & Plan, SQL, Fields, Information, Metadata, Messages & Log); Data Presentation (Standard Grid, Mini-Forms, Hybrid, Single Form, Hybrid-When-Editing); Navigate (first/previous page/previous row/bookmark/next row/next page/last, previous and next bookmark, Locate Row, Jump to Row #); Record (Edit, Insert, Duplicate, Delete, Set Field to null, Undo/Revert); Transaction (Commit, Rollback, Autocommit, Inspect Staged SQL in Right Drawer); Clipboard (Copy, Cut, Paste, Copy Special); Fetch & Sort (Refresh, Local Host Sort, Quick Find, Filter Builder, Clear All Filters & Sorts, Fetch & Page Limits).
- Format & Layout: Display Areas, Alignment, Sizing & Columns (17 controls).
- Transfer & SQL: Export Data, Import Data, Open in SQL Editor, Copy SQL INSERTs, Copy SQL UPDATEs.
- Chrome around it: menu bar (System Session Menu, Data, Edit, View, Applications, Window, Help), a launch strip for the seven applications, a Quick access group, a left drawer (Data Navigator) and a right drawer (staged SQL).
- Behaviour I did not check: whether each control works for each engine.

**C. Comparison.** B is a data viewer with everything a grid needs; A is a SQL editor. The 2026-11-17 design (`docs/en_US/data_navigator_surfaces.rst`) already states two surfaces, Data Viewer and SQL Editor, and "Open in SQL Editor" is on the Transfer & SQL tab. Taken together, B is the better data surface and A is the better SQL surface; the question is whether A survives as the SQL editor (section 8, D1).

**Defects seen in B while capturing** (not caused by the inherited tree):

1. The tab title for PostgreSQL reads `data: 16386` (the table's OID); MySQL reads `data: work_orders`.
2. On MySQL every grid column header carries the key icon (`work_order_id 🔑 asset_id 🔑 technician 🔑 ...`); on PostgreSQL only the key column does. Either MySQL key flags are wrong or the icon means something else there. Needs checking.
3. Both engines show "This provider has not supplied an evidence-bound query template. The editor is intentionally empty." next to a working grid. It is noise for a data viewer.
4. Notices differ in wording by engine ("Inspect this editor session, including its temporary objects and pending catalog changes..." on PostgreSQL, a DDL implicit-commit warning on MySQL). The MySQL one is engine-appropriate; the PostgreSQL one is generic text that does not explain anything to a user.

## 4. Context menus

Inherited PostgreSQL table menu (observed): Count Rows, Create, Drop (Alt+Shift+D), Drop (Cascade), Refresh (F5), Restore, Backup, Import/Export Data, Reset Statistics, Maintenance, Scripts, Truncate, Browse data (Alt+Shift+V), Search Objects (Alt+Shift+S), Query Tool (Alt+Shift+Q), Properties (Alt+Shift+E). Flat, with shortcuts shown.

Provider table menu, PostgreSQL (observed): Edit, Drop, Browse data, To Diagram, then category submenus: Definition and lifecycle, Backup, Restore, Diagnostics and verification, Maintenance, Security and authorization, Object workspace, Generate SQL, Object operations, Information.

Provider table menu, MySQL (observed): Edit, Drop, Browse data, To Diagram, Maintenance, Security and authorization, Object workspace, Generate SQL, Object operations.

Differences:

- Inherited has shortcut keys on a few items and none on the others; provider shows none. The shortcut set is a real usability feature that should survive.
- Inherited has items the provider table menu lacks as direct entries: Count Rows, Truncate, Reset Statistics, Refresh, Scripts as a group. Count Rows and Truncate are two of the most used table actions. Whether they exist elsewhere in the provider menu was not checked (section 8, D3).
- Provider: "Backup" and "Restore" are top-level items on the PostgreSQL table menu; the design puts them under one "Backup and restore" category. The design's nine fixed categories are Create, Open, Definition and lifecycle, Maintenance, Backup and restore, Replication and availability, Security, Diagnostics, Refresh. The observed menus use different names ("Security and authorization", "Object workspace", "Generate SQL", "Object operations", "Information" appear and are not in the list). The design list and the shipped menus have drifted apart.
- Submenus: in the captures a first click on a submenu showed "No options"; the real items appeared only after keyboard navigation. This may be a limit of scripted events, not a user-visible defect, and needs a human check.

## 5. Edit / Properties forms

Legacy PostgreSQL table dialog (observed): tabs General, Columns, Advanced, Constraints, Partitions, Parameters, Security, SQL. General holds Name, Owner, Schema, Tablespace, Partitioned table?, Comment. Advanced holds RLS Policy?, Force RLS Policy?, Replica Identity, Of type, Access Method, Fill factor, Toast tuple target, Parallel workers, Has OIDs?, Unlogged?. Parameters holds the autovacuum settings.

Provider PostgreSQL table form (descriptor): tabs General (8 fields), Columns, Constraints (5), Partitions (5), Options (3: Tablespace, Fill factor, reset), Engine (35 fields), Security (4), Statistics (2). Preview SQL, Apply and Cancel sit at the bottom; Preview SQL showed `COMMENT ON TABLE ...` in the live check.

Comparison:

- The same settings exist in both, in different places. Tablespace is on General in the legacy form and Options in the provider form. The provider form's Engine tab collects 35 fields, mixing alter settings (RLS, replica identity, autovacuum) with create-only LIKE options and foreign-table options. The legacy split (Advanced / Parameters) is easier to scan; the provider split puts too much in "Engine".
- The legacy form has a SQL tab; the provider form has a Preview SQL button. Design rule 8 says "every mutating dialog has a SQL tab"; the provider form does not follow it as written.
- Other engines' table forms: tab usage per engine from the descriptors.

| Engine | General | Columns | Constraints | Partitions | Options | Engine | Security | Statistics |
|---|---|---|---|---|---|---|---|---|
| postgresql | 8 | 1 | 5 | 5 | 3 | 35 | 4 | 2 |
| mysql | 4 | 1 | 4 | | 4 | 21 | | |
| mariadb | 4 | 1 | 5 | 5 | 4 | 11 | | |
| firebird | 5 | 1 | 4 | | 1 | 1 | | |
| sqlite | 3 | 2 | 4 | | 2 | 30 | | |
| duckdb | 2 | 1 | 4 | | | | | |
| cockroachdb | 3 | 1 | 4 | | | 5 | | |
| yugabytedb | 4 | 1 | 4 | | 3 | 7 | | |

(field counts per tab; blank means the engine's form has no such tab). PostgreSQL has by far the heaviest "Engine" tab; MySQL and SQLite follow. DuckDB, Dolt and TiDB have none.

- Coverage: there are 42 PostgreSQL provider forms against 72 legacy node dialogs. The descriptors record `gaps` where a legacy behaviour has no equivalent. PostgreSQL has 30 recorded across its forms (table 6, routine 4, type 4, trigger 3, role 2, and others), including: no per-type length and precision ranges on the column type selector, no cross-field synchronisation (primary key columns, partition key resets), no value editability by partition type, no SSL/TLS tab on the server form, no object-grant grid on role, no foreign-table variant. Other engines: yugabytedb 50, cockroachdb 33, mysql 28, immudb 12, xtdb 6, and 0 to 3 elsewhere. A form marked `complete` can still carry gaps; "complete" in the status field does not mean no gaps.
- Forms present by engine (count): postgresql 42, mariadb 32, mysql 29, firebird 26, yugabytedb 22, duckdb 15, sqlite 13, cockroachdb 11, vitess 11, tidb 10, dolt 8, immudb 5, xtdb 4, and one generic skeleton each for the other 11 connectors.

## 6. Tools and utility dialogs

PostgreSQL opens these through `openInheritedTool` (provider menu entries with the handler `open_inherited_tool`): Backup, Restore, Import/Export, Maintenance, Grant Wizard, Search Objects, Schema Diff, Debugger, Set breakpoint and PSQL. They are legacy modals and panels. Other engines do the equivalent (backup, restore, maintenance, import) as descriptor operation dialogs (`operations.json`), mostly under the Maintenance and Backup/restore categories.

Operation dialogs by menu category (count):

| Category | postgresql | mysql | mariadb | firebird | sqlite | duckdb |
|---|---|---|---|---|---|---|
| backup_restore | 4 | 16 | 6 | 7 | 4 | 7 |
| create | 2 | 3 | | | | |
| diagnostics | 11 | 6 | 16 | 5 | 23 | 9 |
| lifecycle | 9 | 10 | 10 | | | |
| maintenance | 35 | 53 | 57 | 24 | 185 | 12 |
| open | 2 | 1 | | | | |
| refresh | 1 | 1 | | | | |
| replication | 4 | 19 | 1 | 1 | | |
| security | 10 | 14 | 4 | 7 | 2 | 7 |

Observations:

- PostgreSQL's backup and restore are 4 descriptor operations plus the legacy Backup and Restore dialogs; the legacy ones are what users reach first. Opened on the demo, the legacy Maintenance and Import/Export dialogs said "Utility not found" (no vendor binary configured), so they still depend on host utilities that the 2026-12-12 decision is replacing natively. The legacy Backup dialog did not open from the menu in my attempt.
- SQLite has 214 operation dialogs, 185 of them in Maintenance. A category with 185 entries is not a usable menu; it needs grouping or a different surface.
- `maintenance` holds the most operations on every engine, so the category is a catch-all rather than a classification.

## 7. Menu labels and tool entries across engines

The descriptor `tools.json` files define the Object Explorer entries per engine. Same function, different labels, from the real data (`tools_core.json`):

| Function | postgresql | mysql | mariadb | firebird | sqlite | duckdb |
|---|---|---|---|---|---|---|
| Open the dashboard | PostgreSQL dashboard | Open dashboard | Dashboard | Firebird database dashboard | SQLite database dashboard | DuckDB database dashboard |
| Edit the dashboard | Edit PostgreSQL dashboard | Edit dashboard | (Dashboard designer) | Edit dashboard | Edit SQLite dashboard | Edit DuckDB dashboard |
| Search metadata | Search Objects | Search objects | Search objects | Search Firebird metadata | Search objects | Search objects |
| Test data | Generate PostgreSQL test data | Generate test data | Test data | Generate Firebird test data | Generate SQLite test data | Generate DuckDB test data |
| Monitoring settings | Configure PostgreSQL monitoring | Configure monitoring collection | Monitoring policy | Configure monitoring collection | Configure SQLite monitoring collection | Configure DuckDB monitoring collection |
| Privileges | Grant Wizard | Manage Database Privileges | Manage Database Privileges | Manage Firebird grants and privileges | | |
| Catalog / DDN | PostgreSQL catalog DDN | Capture metadata and DDN | Catalog & DDN | Search Firebird metadata | SQLite metadata and DDN diagrams | DuckDB metadata and DDN diagrams |
| Import | Import data archive | Import data archive | Import data archive | Import Firebird data archive | | |

Problems visible in the table:

- Engine names inside labels (rule 7 in the design says labels "name the action, never the engine"): 58 of the 191 distinct labels in the six engines' files contain the engine name: Firebird 20 of 44, DuckDB 18 of 25, SQLite 12 of 25, PostgreSQL 8 of 38, MySQL and MariaDB none. PostgreSQL even mixes the styles: "Search Objects" has no engine name, "Configure PostgreSQL monitoring" does.
- Capitalisation and wording differ for the same action ("Search Objects" / "Search objects"; "Dashboard" / "Open dashboard" / "<Engine> database dashboard").
- Some features exist on one engine only and have no equivalent attempted elsewhere: Firebird's trace, event monitor, lock diagnostics, ODS migration; SQLite's RBU and integrity checks; DuckDB's COPY, extensions and attachments; PostgreSQL's LISTEN/NOTIFY, large objects and 2PC. Several are legitimately engine-specific; whether each sits in the right category is not settled.
- Only PostgreSQL has a Resource-scope Debug, Set breakpoint, INSERT/UPDATE/DELETE script, Grant Wizard, Maintenance, Backup and Restore on the object menu; for others these actions are on the database or endpoint scope.

## 8. Engine-specific panels and drawers

The design (rule 6) says new panels must not be created and the existing 113 should be reduced. `web/pgadmin/static/js/Dialogs/` holds 141 files: Firebird 46, MySQL 32, SQLite 18, DuckDB 10, MariaDB 3, PostgreSQL 11 (Binary chunk, Catalog, Continuity, Large-object files, Logical stream, Monitoring, Replication temporary slots, Server catalog, Temporary slots, Test data, Trend view), the rest shared. Lint ceilings recorded in `tools/ui_lint_maximums.json`: 301 JSON controls in provider forms, 242 MUI imports, 111 engine-literal branches in UI code, 112 engine panels, 14 engine branches in the context menu, 135 engine-property branches, 22 in security UI. These ceilings only go down; they are not zero.

Inside the shared surfaces, engine differences are carried by one file per engine (Data*Tools, Sql*Diagnostics), 210 to 938 lines each (PostgreSQL 210 and 235, MySQL 508 and 393, Firebird 589 and 938). Examples of what each adds: PostgreSQL: row SQL generation, value/encoding/TOAST inspector, EXPLAIN options (BUFFERS, SETTINGS, GENERIC_PLAN), session framing and grammar validation; MySQL: spatial staging, per-statement query attributes, native operator graph; MariaDB: optimizer flagset and session variable assignment; Firebird: BLOB and array stream reader, EDS pool, attachment statistics, persistent history; SQLite: PRAGMA and limit tuning, ATTACH builder, VDBE bytecode; DuckDB: attached catalogs, runtime settings, extension inventory. This is the right kind of difference (native features) but it is implemented as a separate panel per engine rather than through shared controls, which is why the same action looks different across engines.

## 9. Navigator (tree) structure

Each engine declares its own groups. PostgreSQL: Databases and schemas, Tables and views, Types/routines/triggers, Text search, Replication, Security, Foreign data, Storage and access methods (alphabetical). MySQL: Servers, Databases, Tables, Views, Routines, Events, Storage, Security, Extensions, Federation, Replication, Configuration. MariaDB: Topology, Databases and schemas, Tables and views, Routines and triggers, Scheduled events, Storage, Security, Plugins, Replication. Firebird uses a declared (not alphabetical) order with Monitoring, Programming, Procedures, Domains, Filters, Exceptions, External functions, Functions, Packages, Sequences, Security. SQLite: four groups. DuckDB: six, including Analytics.

Differences without an obvious reason: "Tables and views" is one group on PostgreSQL, MariaDB, SQLite and DuckDB, but "Tables" and "Views" are separate on MySQL; Firebird lists "Functions" and "Procedures" as separate top groups while PostgreSQL and MySQL group routines; sort order is declared for Firebird only.

## 10. Decisions needed

For each, a recommendation. None has been applied.

| # | Question | Options | Recommendation |
|---|---|---|---|
| D1 | What is Browse data and what is the SQL editor? | (a) Browse data is the Data Navigator viewer, the SQL editor is the Data Navigator SQL Editor, the legacy Query Tool is retired; (b) keep the legacy Query Tool as PostgreSQL's SQL editor | (a), as the 2026-11-17 design states. Port the legacy Query Tool features that the SQL Editor lacks first (Query History, Scratch Pad, Macros, Explain options, Notifications). Needs a feature diff, which this report does not contain. |
| D2 | Which tree is the default for PostgreSQL? | inherited / provider | Provider, as planned (M2 to M7). It stays opt-in until the G3 conditions close; my click-through covered only the table and function paths. |
| D3 | Does the provider table menu keep the inherited quick actions (Count Rows, Truncate, Reset Statistics, Refresh, Scripts) and shortcut keys? | yes / no | Yes. Define a shortcut and quick-action rule for the provider menu so every engine gets it. |
| D4 | Which menu category list is authoritative: the nine in the design or the labels actually shipped? | design / shipped | Reconcile to one list and enforce it with the existing descriptor validator. |
| D5 | Edit/Properties: legacy split (Advanced, Parameters, SQL tab) or provider split (Options, Engine, Preview SQL button)? | legacy / provider / merge | Merge: keep the provider's declarative forms, but split the 35-field Engine tab into Advanced and Parameters-style tabs shared by every engine, and give each mutating form a SQL tab (rule 8). |
| D6 | Label rules for tool entries | free / enforced | Enforce: action names, no engine names, one capitalisation, one name per function across engines (section 7). Add a lint on `tools.json`. |
| D7 | Large categories (SQLite Maintenance 185, MySQL 53) | leave / group / separate surface | Group by object kind and function; consider a searchable operations panel for categories over a threshold. |
| D8 | Engine panels: dissolve into shared controls or keep per engine | dissolve / keep | Dissolve where the control exists on another engine (EXPLAIN, session variables, statistics); keep native-feature panels (BLOB stream reader, spatial staging, PRAGMAs) but open them from a shared "Tools" slot, not from separate surfaces. |
| D9 | Tool entry points for PostgreSQL: legacy modals or operation dialogs | legacy / operation dialogs | Operation dialogs, consistent with the other engines and with the native replacement of vendor binaries. |
| D10 | Missing functionality on a form: surface it, or remove the control? | per `gaps` list | Fix per gap; start with the 30 PostgreSQL gaps and the 50 YugabyteDB and 33 CockroachDB gaps, which share the PostgreSQL forms. |

## 11. What I could not establish

- A feature-by-feature diff between the legacy Query Tool and the Data Navigator SQL Editor (needed for D1).
- Live behaviour of MariaDB, Firebird, SQLite, DuckDB and the parity engines; they are compared from descriptors only.
- How the surfaces look: layout, density, visual weight. The browser screenshot tool does not return frames in this environment, so the comparison is structural. A human review of side-by-side screenshots should confirm sections 3 to 5 before D1 to D5 are decided.
- Whether every provider control works on every engine (the ribbon being identical does not prove each engine implements each control).

## 12. Suggested order after decisions

1. D1 and D3: Browse data and quick actions, since they are what users meet first.
2. D4 and D6: category list and labels (a descriptor change plus lint; small).
3. D5: shared tab layout for Edit forms, applied to table, column, index, routine first.
4. D9 and D7: tools as operation dialogs, grouping large categories.
5. D8 and D10: dissolve panels and close gaps per engine.
