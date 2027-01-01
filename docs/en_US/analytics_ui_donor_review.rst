BI module: donor UI review and normalised function and form set
===============================================================

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked that day: the form reference codes this page cites exist, and the source files and `cde_` table names it names exist in the repository. This page describes the first-pass BI that the Analytics module supersedes (`docs/ANALYTICS_MODULE.md`, AD-15: those surfaces are retired once the owner accepts the conversion report). The behaviour described was not re-run.*

Status
------

Draft for owner review, 2026-11-29. This is the "c" step of the BI UI work.
It follows :doc:`analytics_ui_design_definition` and feeds :doc:`analytics_ui_specification`.

**Clean-room rule.** The two products were read only to learn *what screens,
forms and functions a BI tool needs*. No code, text or design is reused.
Entries below are in our own words and use our own names. Metabase and Superset
are references only (``AGENTS.md``, BI decisions 2026-11-08).

Sources (cloned under ``/home/dcalford/Sandbox/donor_release_acquisition/``):

* **Metabase** release ``v0.65.7.4``, open-source edition. The ``enterprise/``
  tree and plugin-gated features were excluded (different licence); they are
  listed once in section 8.
* **Apache Superset** release ``6.1.0``.
* **Microsoft SSIS and SSAS** cannot be reviewed (closed source). Their role is
  conceptual only: SSIS informs data movement and scheduling (already ScratchBird Studio
  ETL and migration surfaces), SSAS informs the semantic/cube model (already the
  cube designer and the BI models store). No SSIS/SSAS screen is claimed here.

Method and limits. Both reviews read route tables, menu registration, UI label
strings, user documentation and folder structure; they did not read every
component. Field lists, operator lists and exact defaults are therefore partly
inferred, and each review marks unverified items. Those marks are carried
into the "Notes" column as *unverified*. Counts: Metabase about 76 screen rows
(roughly 150 routes) and 88 dialog entries (about 125 sub-dialogs); Superset about 33
screens and 78 dialog entries (about 65 distinct).

How to read the tables
----------------------

Each row is one normalised function or form with a stable identifier. **M** and
**S** say whether Metabase and Superset have it; "-" means they do not (or
it is enterprise-only). **Disp.** is the proposed disposition:

``R``  Reuse an existing ScratchBird Studio component or backend as is.

``A``  Adopt: build it for BI, using the shared primitives.

``D``  Defer: valuable but outside the first BI release (reason stated).

``X``  Exclude: not appropriate for ScratchBird Studio (reason stated).

Dispositions are proposals for the owner. They apply the recorded owner decisions
(designs stored as SBN with versions and acceptance, no write-back in the first
release, display-only dashboard server, BYOK AI drafting only, importers for
Superset then Metabase bundles, one structured query model shared with the visual
SQL builder).

1. Observations that shape the module
--------------------------------------

#. **Both products are object-and-library products.** Everything the user makes
   (question/chart, dashboard, model/dataset, metric) is an item that lives in
   a library, has an owner, a description, a history, favourites and sharing.
   Metabase organises items in a collection tree; Superset in flat lists with
   tags, certification and favourites. ScratchBird Studio should offer the tree
   (a drawer navigator fits the Data Navigator pattern) plus tags and
   certification.
#. **Authoring is split into a guided builder and a code editor**, both ending
   in the same visual result. Metabase's guided builder is a vertical chain of
   steps (data, join, custom column, filter, summarise, sort, limit). Superset's
   is a form of query controls beside a chart. ScratchBird Studio already has a visual
   SQL builder and a SQL editor, which maps to both.
#. **Charts are a catalogue with per-type settings.** Superset has more than 60
   chart types; Metabase about 20. Settings fall into the same few groups:
   data mapping, display, axes, formatting, conditional formatting.
#. **Dashboards are a grid of cards plus filters.** Both have filter widgets
   connected to cards, cross-filtering, drill, tabs, text cards, auto-refresh,
   fullscreen, export and embedding. The editing mode is separate from the
   viewing mode (matches the owner's display-only viewer rule).
#. **Data modelling is a thin semantic layer.** Both let users curate field
   meaning, formats, metrics, reusable filters and (Superset) folders and row-level
   rules. ScratchBird Studio has a richer cube designer and BI models store already.
#. **Administration is large but mostly generic** (users, groups, permissions,
   authentication, email/Slack, caching, tasks, logs, themes). ScratchBird Studio already
   owns these at the project level and must not duplicate them inside BI.
#. **The two products differ most in what they hide.** Metabase hides SQL from
   most users and leads with questions and dashboards; Superset exposes the
   dataset/control panel directly. A ScratchBird Studio BI that uses one consistent
   TiB per task and shows capability honestly can serve both audiences.

2. Normalised functions
-----------------------

2.1 Shell, discovery and home
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - A01
     - Home / user dashboard with recents, popular and favourite items
     - ✓
     - ✓
     - R
     - The project User Dashboard already exists with hot buttons; BI adds
       "recent / favourite BI items" cards. Saved Quick Queries are already pinnable.
   * - A02
     - Global search across items, with filters (type, creator, date, verified)
     - ✓
     - -
     - A
     - Superset has per-list search only. Search covers questions, dashboards,
       models, metrics, collections; also match SQL text of questions.
   * - A03
     - "New" menu: question, SQL query, dashboard, collection, model, metric
     - ✓
     - ✓
     - A
     - Menu entry under the BI menu and TiB "New" split button; not a free-floating "+" control.
   * - A04
     - Command palette (create, search, jump to a setting)
     - ✓
     - -
     - D
     - Only if the project shell gets a palette; not a BI concern.
   * - A05
     - Bookmarks / favourites, reorderable in the navigator
     - ✓
     - ✓
     - A
     - Per-user; shows in drawer top group and on Home.
   * - A06
     - Recents (viewed, edited, created)
     - ✓
     - ✓
     - A
     - Drawer group and Home card.
   * - A07
     - Keyboard shortcut cheat sheet
     - ✓
     - ✓
     - R
     - Use the shell's existing shortcut mechanism; every TiB action has a key path.
   * - A08
     - First-run setup wizard (language, admin, database)
     - ✓
     - -
     - X
     - Project onboarding already exists; BI starts from registered Data Sources.
   * - A09
     - Getting-started guide cards
     - ✓
     - -
     - D
     - Empty states with a call to action cover it for now.
   * - A10
     - Theme: light/dark/system, language, per-user preferences
     - ✓
     - ✓
     - R
     - Project Preferences (tone, language, palettes, zoom). BI must obey them.

2.2 Organisation: collections, tags, sharing of library items
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - B01
     - Collection tree (nested), personal collections, root
     - ✓
     - -
     - A
     - Drawer navigator; personal area per user; "Our analytics" becomes the shared root.
   * - B02
     - Item lists with table and card view, sort, filters, bulk select
     - ✓
     - ✓
     - A
     - One shared list component (list of items in a collection, search results,
       trash, tagged items). Bulk bar: Move, Tag, Export, Trash.
   * - B03
     - Create/rename/describe a collection; official/certified marker
     - ✓
     - ✓
     - A
     - Certification (who, details, date) is shared by items.
   * - B04
     - Tags (create, bulk tag, tag page of everything tagged)
     - -
     - ✓
     - A
     - Tags are cross-cutting; collections are the hierarchy.
   * - B05
     - Pinned items shown as large cards at the top of a collection
     - ✓
     - -
     - A
     - Matches home hot buttons.
   * - B06
     - Move (drag and drop, dialog), duplicate (with or without contained items)
     - ✓
     - ✓
     - A
     - Duplicate is a copy of the SBN item as a new Draft.
   * - B07
     - Trash with restore and permanent delete
     - ✓
     - -
     - A
     - Superset deletes at once with confirmation; trash is safer and fits the
       "preserve versions" rule. Permanent delete needs typed confirmation.
   * - B08
     - Item history / revisions with revert
     - ✓
     - -
     - R
     - The design store keeps every version with directed save points and statuses
       (Draft, In-progress, In-review, Accepted); revert is "load as new draft".
   * - B09
     - Verify / certify an item
     - -
     - ✓
     - A
     - Certification fields on the item (certified by, details). Metabase's
       moderation is enterprise.
   * - B10
     - Collection permissions (curate / view / none per group)
     - ✓
     - -
     - R
     - Project authorization decides who sees which BI parts (project shell);
       collection-level grants are stored with the collection.
   * - B11
     - Owners on items (face pile)
     - -
     - ✓
     - A
     - Owner and "last edited by" on every item; required for acceptance.
   * - B12
     - Item "info" panel: description, creator, last editor, source, ID, usage
     - ✓
     - ✓
     - R
     - Right drawer inspector (Properties) for the selected item.
   * - B13
     - Events and timelines attached to collections, shown on time charts
     - ✓
     - ✓
     - D
     - Superset: annotation layers. Valuable for time charts (deployments,
       outages); defer to a second release, design the chart overlay now.
   * - B14
     - Clean up unused items, move questions into dashboards
     - ✓
     - -
     - D
     - Housekeeping; needs usage statistics first.
   * - B15
     - Import and export of items as bundles
     - -
     - ✓
     - A
     - SBN is the exchange format (design store import/export). Superset ZIP then
       Metabase bundle importers are separate owner-approved items (section 9).

2.3 Data sources and the semantic layer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - C01
     - Database connection manager (wizard, test, SSH, SSL)
     - ✓
     - ✓
     - R
     - Applications > Data Sources already owns this. BI never opens a second
       connection manager; it picks registered connectors.
   * - C02
     - Browse databases, schemas and tables; table and field detail
     - ✓
     - ✓
     - R
     - The Data Explorer tree and the object properties inspector.
   * - C03
     - Schema sync, rescan of field values, schedules
     - ✓
     - -
     - R
     - Provider catalogue refresh; BI shows the state of the metadata it uses.
   * - C04
     - Upload CSV, Excel, columnar into a database
     - ✓
     - ✓
     - D
     - Import already exists in the Data Navigator transfer tools; a BI shortcut
       can come later.
   * - C05
     - Dataset (physical table or virtual SQL) as the unit charts are built on
     - -
     - ✓
     - A
     - Maps to a **BI model** (semantic-model store): a table, a view or a saved
       query with curated fields. Superset's dataset editor tabs become model
       editor tabs.
   * - C06
     - Model: a saved query promoted to a reusable source, with per-column metadata
     - ✓
     - ✓
     - A
     - Same object as C05; one concept, "Model".
   * - C07
     - Metrics (saved aggregations), dimension curation, default grouping
     - ✓
     - ✓
     - A
     - Metric editor with definition, format, default time grain, certification.
   * - C08
     - Segments (saved filters) and measures (table-level aggregations)
     - ✓
     - -
     - A
     - Saved filters live with the model; shown in the filter and summarise pickers.
   * - C09
     - Calculated columns with expression editor
     - ✓
     - ✓
     - A
     - Expression editor with autocomplete and function help; uses SBsql-shaped
       expressions, translated per engine.
   * - C10
     - Field metadata: semantic type, visibility, formats, display values, JSON unfolding
     - ✓
     - ✓
     - A
     - Same field-type defaults used by the Data Viewer (font and alignment by
       type); BI adds semantic type and display remapping.
   * - C11
     - Folders to organise fields in a model
     - -
     - ✓
     - D
     - Nice for large models; model editor reserves the tab.
   * - C12
     - Row-level security rules
     - -
     - ✓
     - D
     - Needs the project authorization model; record the requirement, do not
       emulate in the UI.
   * - C13
     - Per-model cache timeout, per-source cache settings, clear cache
     - ✓
     - ✓
     - A
     - Result cache exists (analytics_saved_questions). Settings in the model and source
       properties; "clear cache" is an action.
   * - C14
     - Transforms (persisted tables built by queries, jobs, run history)
     - ✓
     - -
     - X
     - Data movement belongs to the ETL and migration modules (the SSIS
       analogue). BI can read their output, not run them.
   * - C15
     - Glossary of business terms
     - ✓
     - -
     - D
     - Candidate for the shared Help > Glossary; link from field descriptions.
   * - C16
     - Data reference pages (read-only docs per table and field)
     - ✓
     - -
     - R
     - The Metadata content of the Data Navigator already shows this.
   * - C17
     - Persisting a model as a warehouse table
     - ✓
     - -
     - X
     - Writes to the database; outside BI. Use ETL.

2.4 Query authoring
~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - E01
     - Guided query builder: source, join, filter, summarise/group, sort, limit
     - ✓
     - ✓
     - R
     - One structured query model shared with the visual SQL builder (owner
       decision). BI shows it as a **Query** surface with step panels.
   * - E02
     - Multi-stage query (filter after summarise, join after summarise)
     - ✓
     - -
     - A
     - Include "fan-out" warnings for joins (owner decision).
   * - E03
     - Custom columns and custom aggregates with an expression editor
     - ✓
     - ✓
     - A
     - See C09.
   * - E04
     - Join builder: type, left and right keys, extra conditions
     - ✓
     - -
     - A
     - Engine availability of join types shown honestly (disabled with reason).
   * - E05
     - Filter builder per column type, relative dates, set of values
     - ✓
     - ✓
     - A
     - Operators by type; relative and calendar date choices.
   * - E06
     - Summaries: metrics + group-by with automatic time bucketing and numeric binning
     - ✓
     - ✓
     - A
     - Time grain control and bin control per group-by column.
   * - E07
     - SQL editor: syntax colour, autocomplete, run, run selection, format, history
     - ✓
     - ✓
     - R
     - The SQL Editor surface of the Data Navigator, opened from a question.
   * - E08
     - Query variables / template parameters (text, number, date, field filter, optional clause)
     - ✓
     - ✓
     - R
     - SQL Editor already has parameter detection and binding; BI adds the
       link from a dashboard filter to a parameter.
   * - E09
     - Snippets (reusable SQL fragments, folders)
     - ✓
     - -
     - R
     - Existing snippets and saved queries.
   * - E10
     - Convert SQL to the visual model, and view the SQL of a visual query
     - ✓
     - ✓
     - R
     - ``sql_to_question`` with fidelity reporting exists (exact, lossy, none).
   * - E11
     - Query preview with row limit, timing, cancel
     - ✓
     - ✓
     - R
     - Data Navigator result pipeline, cancel and truncation messages.
   * - E12
     - Estimate query cost / validate query
     - -
     - ✓
     - R
     - Provider Prepare Statement and EXPLAIN where an engine supports it.
   * - E13
     - Create table/view as (CTAS/CVAS) from SQL Lab
     - -
     - ✓
     - X
     - DDL from a BI tool; use the SQL Editor and native-operation review.
   * - E14
     - Samples / raw data of a source next to the chart
     - ✓
     - ✓
     - A
     - Content choice "Data" in the stacked display area.
   * - E15
     - Time comparison, rolling window, resample, cumulative, forecast
     - ✓
     - ✓
     - A
     - Group "Analysis" in the chart data settings; forecast marked optional.
   * - E16
     - Save as new / overwrite, with destination and dashboard to add to
     - ✓
     - ✓
     - A
     - Save dialog with Draft status and "Add to dashboard" choice.
   * - E17
     - AI-assisted question building
     - ?
     - -
     - A
     - Owner decision: optional BYOK drafting that searches existing items first
       and produces only a draft for review. Metabase availability in the open
       edition is unverified.

2.5 Visualisation
~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - F01
     - Chart type gallery with search, categories, recommendation and switch-keeping-settings
     - ✓
     - ✓
     - A
     - Gallery dialog plus a compact switcher in the TiB. Changing type offers
       to keep compatible settings.
   * - F02
     - Tables: column order, visibility, formats, conditional formatting, freeze, pagination
     - ✓
     - ✓
     - R
     - The shared grid and column display settings; BI adds conditional formatting.
   * - F03
     - Pivot table with rows, columns, measures, totals
     - ✓
     - ✓
     - A
     - Drop zones for rows, columns and measures; subtotal and total options.
   * - F04
     - Single number, trend vs period, progress, gauge
     - ✓
     - ✓
     - A
     - Group "Indicators".
   * - F05
     - Cartesian: line, area, bar, row, combo, scatter/bubble, waterfall, histogram, box plot
     - ✓
     - ✓
     - A
     - One settings pattern: Data (axes, series), Display (stack, labels, legend, goal),
       Axes (scale, range, ticks).
   * - F06
     - Part to whole: pie, donut, sunburst, treemap, funnel
     - ✓
     - ✓
     - A
     - Minimum slice grouped as "Other".
   * - F07
     - Flows and networks: sankey, graph, tree, chord
     - ✓
     - ✓
     - D
     - After the core families.
   * - F08
     - Heatmap, calendar heatmap, matrix
     - ✓
     - ✓
     - A
     - Heatmap with the scheme-aware palette; calendar as a later addition.
   * - F09
     - Maps: points, regions, grid, deck.gl layers, custom GeoJSON regions
     - ✓
     - ✓
     - D
     - Needs map settings and tile sources; core release shows region and point maps only if the map base is available.
   * - F10
     - Text and markup chart (handlebars-style), word cloud and other niche types
     - -
     - ✓
     - X
     - Free HTML templates conflict with the safe-rendering rule; word cloud and
       the legacy niche types are not in scope.
   * - F11
     - Detail (single record) and list view
     - ✓
     - -
     - R
     - The Data Viewer full-form and mini-form presentations.
   * - F12
     - Series colour, scheme, per-series override, legend, tooltip, number and date formats
     - ✓
     - ✓
     - A
     - Series colours come from the active colour scheme (fixes the existing gap
       that BI charts use fixed hues). Number/currency formats shared with the grid.
   * - F13
     - Conditional formatting rules by operator, colour or gradient
     - ✓
     - ✓
     - A
     - One rule editor for tables, pivots and indicators.
   * - F14
     - Reference lines and goals, trend lines, annotations
     - ✓
     - ✓
     - A
     - Goal and trend are chart settings; annotation layers are B13.
   * - F15
     - Small multiples (one chart per category)
     - -
     - ✓
     - D
     - Superset's matrixify; design the settings area now.
   * - F16
     - Chart context actions: drill to detail, drill by, filter by value, zoom, X-ray
     - ✓
     - ✓
     - A
     - Click menu on marks. X-ray (auto-generated exploration) deferred.
   * - F17
     - "View as table", view query, export, full screen for one chart
     - ✓
     - ✓
     - A
     - Chart "..." menu; same export dialog as the grid.

2.6 Dashboards
~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - G01
     - Dashboard viewer: header, filter bar, tabs, cards, refresh state
     - ✓
     - ✓
     - A
     - Display only (owner rule). Layout editing is in the separate designer.
   * - G02
     - Dashboard editor: grid, drag and resize, add question or layout element
     - ✓
     - ✓
     - A
     - Opens from the viewer's authorised menu item; same SBN designer libraries.
   * - G03
     - Card types: chart, text/markdown, heading, link, iframe, divider, section templates
     - ✓
     - ✓
     - A
     - Iframe only for allow-listed domains; text is safe Markdown.
   * - G04
     - Tabs on a dashboard
     - ✓
     - ✓
     - A
     - Add, rename, reorder, duplicate, delete with consequences shown.
   * - G05
     - Dashboard filters: text, number, date range, time grain, time column, location, boolean, ID
     - ✓
     - ✓
     - A
     - Defaults, required flag, single or multiple, value source (field, model or custom list).
   * - G06
     - Filter-to-card connection mapping, auto-connect, unmapped warnings
     - ✓
     - ✓
     - A
     - A mapping grid and a card-highlight mode. Server-side validation exists (check_mappings).
   * - G07
     - Dependent (linked) filters
     - ✓
     - ✓
     - A
     - Choices limited by another filter.
   * - G08
     - Filter scoping: which cards or tabs a filter applies to
     - -
     - ✓
     - A
     - Scope tree dialog.
   * - G09
     - Click behaviour per card: cross-filter, highlight, go to a target, none
     - ✓
     - ✓
     - A
     - Owner defaults: card click cross-filters; per-card override
       ``cross_filter``, ``highlight``, ``none``; drill-through carries the full filter context.
   * - G10
     - Filters auto-apply or apply on demand, reset all
     - ✓
     - ✓
     - A
     - Owner default: auto-apply; personal filter state unless pinned by the author.
   * - G11
     - Auto-refresh interval, force refresh, "last updated"
     - ✓
     - ✓
     - A
     - Interval dialog; cached results show their age.
   * - G12
     - Fullscreen, night/kiosk mode, print, export as PDF/image
     - ✓
     - ✓
     - A
     - Kiosk mode serves the dashboard server (display-only).
   * - G13
     - Dashboard properties: title, slug, owners, certification, tags, refresh, theme, CSS, JSON metadata
     - ✓
     - ✓
     - A
     - No free CSS or raw metadata JSON (rules 4 and 9); theme from the colour scheme.
   * - G14
     - Concurrent-edit guard and overwrite confirmation
     - ✓
     - ✓
     - R
     - Owner rule: no concurrent editing; changes are detected on save and merged through an SBN diff.
   * - G15
     - Per-card visualisation overrides and extra series
     - ✓
     - -
     - A
     - Card settings side panel.
   * - G16
     - Action button cards (write-back forms)
     - ✓
     - -
     - X
     - Owner decision: no BI write-back in the first release.
   * - G17
     - Monitoring metric panels on a dashboard
     - -
     - -
     - A
     - Imported monitoring cards are static snapshots, never live collector values.
   * - G18
     - X-ray automatic dashboards from a table
     - ✓
     - -
     - D
     - Possible later with the AI draft path.

2.7 Sharing, embedding, export
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - H01
     - Permalink / copy link, email link
     - ✓
     - ✓
     - A
     - Link includes filter state.
   * - H02
     - Public link (anonymous), revoke list
     - ✓
     - -
     - R
     - Backend exists (analytics_embedding, analytics_permissions). Outward effects are
       reviewed, separate switches (owner rule).
   * - H03
     - Signed embed with locked and editable parameters, allowed domains, preview
     - ✓
     - ✓
     - R
     - Embedded views backend exists; BI supplies the Publish dialog.
   * - H04
     - Download: CSV, XLSX, JSON, PNG, PDF; formatted versus raw
     - ✓
     - ✓
     - R
     - The existing export dialog (csv, tsv, json, xlsx, ods, pdf, SQL).
   * - H05
     - Streaming export for large results
     - -
     - ✓
     - R
     - Existing export with progress and cancel.
   * - H06
     - Remote display server for dashboards
     - -
     - -
     - A
     - Owner decision: display-only viewer mode, explicit publishing identity,
       device tokens that only narrow via fixed filters. Neither donor has this
       exact shape.
   * - H07
     - Invite someone to view
     - ✓
     - -
     - X
     - User management is a project concern.

2.8 Alerts, subscriptions and channels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - I01
     - Alert on a question (result exists, above or below a goal)
     - ✓
     - ✓
     - R
     - Backend: bi_alerts. Alerts and subscriptions are separate reviewed switches.
   * - I02
     - Dashboard subscription (schedule, filters, attachments, skip if empty)
     - ✓
     - ✓
     - A
     - Schedule editor with timezone, "send now" test, grace period.
   * - I03
     - Reports of a chart or dashboard (PNG, PDF, CSV, text)
     - ✓
     - ✓
     - A
     - Same dialog as subscriptions.
   * - I04
     - Delivery channels: email, Slack, webhook (settings)
     - ✓
     - ✓
     - R
     - Project-level channel settings; BI offers a channel picker only.
   * - I05
     - Run logs and statuses of alerts and reports
     - ✓
     - ✓
     - A
     - Table with state, started, duration, error.
   * - I06
     - My notifications and unsubscribe
     - ✓
     - -
     - A
     - Account-level list.
   * - I07
     - Admin overview of all alerts, change owner, bulk delete
     - ✓
     - -
     - A
     - Administration view, permission gated.

2.9 Administration
~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 9 33 5 5 5 43

   * - ID
     - Function
     - M
     - S
     - Disp.
     - Notes
   * - J01
     - Users, groups, roles, permissions grids
     - ✓
     - ✓
     - R
     - Project Settings authorization. BI declares which BI actions can be
       permitted (the ``t_actions`` model); it does not add a user manager.
   * - J02
     - Authentication providers (LDAP, Google, SSO, API keys)
     - ✓
     - ✓
     - X
     - Project concern.
   * - J03
     - Row and column security, impersonation
     - -
     - ✓
     - D
     - See C12.
   * - J04
     - Application settings: site name, URL, homepage, usage data, localisation
     - ✓
     - ✓
     - R
     - Application Settings and Global Settings (shell gear).
   * - J05
     - Caching policies (default, per source, per item)
     - ✓
     - ✓
     - A
     - BI Application Settings page "Caching".
   * - J06
     - Background tasks, scheduled jobs, logs, erroring questions
     - ✓
     - ✓
     - A
     - "BI Monitor" view: failing questions and alerts, slow questions, runs.
   * - J07
     - Action / audit log
     - -
     - ✓
     - R
     - Project audit; BI contributes its events.
   * - J08
     - Themes and custom CSS templates
     - ✓
     - ✓
     - X
     - Colour schemes already exist; free CSS is excluded for safety.
   * - J09
     - Annotation layers admin
     - -
     - ✓
     - D
     - See B13.
   * - J10
     - Maps settings (tile server, custom regions)
     - ✓
     - -
     - D
     - With F09.
   * - J11
     - Embedding settings (secret, origins)
     - ✓
     - ✓
     - R
     - Existing embedding backend.
   * - J12
     - Public sharing master switch and revoke list
     - ✓
     - -
     - R
     - Existing permission model; BI shows the list.
   * - J13
     - Uploads settings
     - ✓
     - ✓
     - D
     - With C04.
   * - J14
     - Plugin and extension management
     - -
     - ✓
     - X
     - Not in scope.

3. Normalised forms and dialogs
--------------------------------

One list of the forms and dialogs the BI module needs, merged from the two
catalogues. Names are ours. "Donor items" counts the matching entries in the two
reviews. Forms marked **new** need a descriptor and a stable ``SR-F`` reference
when built; those marked **reuse** already exist.

.. list-table::
   :header-rows: 1
   :widths: 9 24 24 28 15
   :class: longtable

   * - ID
     - Form or dialog
     - Opens from
     - Fields and actions
     - Disposition
   * - FM01
     - Save item
     - Save in Question, Dashboard, Model, Metric
     - Name, description, collection, status (Draft/In-progress/In-review/Accepted),
       Save new or replace, "add to dashboard" and tab. Save, Cancel.
     - new
   * - FM02
     - New collection / Edit collection
     - Navigator, collection menu
     - Name, description, parent, official flag. Create/Save.
     - new
   * - FM03
     - Move item
     - Item menu, drag target
     - Destination tree (collections, dashboards for questions). Move.
     - new
   * - FM04
     - Duplicate item
     - Item menu
     - Name, collection, "also copy contained items". Duplicate.
     - new
   * - FM05
     - Trash confirmation / Delete permanently
     - Item menu, Trash view
     - Consequence list (dashboards using it, alerts), typed name for permanent.
     - new
   * - FM06
     - Item properties
     - Right drawer, item menu
     - Description, owners, tags, certified by and details, cache timeout.
     - new
   * - FM07
     - Tags editor and bulk tag
     - Item menu, bulk bar
     - Tag multi-select, create tag. Save.
     - new
   * - FM08
     - Collection permissions
     - Collection menu
     - Group by level grid (Curate, View, None). Save.
     - new
   * - FM09
     - Chart type gallery
     - Visualisation group, chart switcher
     - Category list, search, tiles with preview and description. Select.
     - new
   * - FM10
     - Keep settings on type change
     - Chart type change
     - Yes keep compatible, No reset.
     - new
   * - FM11
     - Chart settings panel
     - Visualisation tab, chart gear
     - Sections by family: Data, Display, Axes, Colours, Labels, Analysis. Live apply.
     - new (right drawer)
   * - FM12
     - Metric/aggregate picker
     - Summarise step, chart data
     - Tabs Saved, Simple (function + field), Expression; label.
     - new
   * - FM13
     - Filter condition editor
     - Filter step, chart filters
     - Field, operator by type, values; tabs Simple and Expression.
     - reuse (visual SQL builder filter) + extend
   * - FM14
     - Time range picker
     - Date filters
     - Preset last/previous/current, custom, advanced expression, resolved range preview.
     - new
   * - FM15
     - Expression editor
     - Custom column, custom metric, filter
     - Name, expression with autocomplete and function help, check, Done.
     - new
   * - FM16
     - Join editor
     - Join step
     - Right source, type, key pairs, extra conditions, columns kept.
     - reuse (visual SQL builder) + extend
   * - FM17
     - Conditional formatting rule
     - Table/pivot/indicator settings
     - Fields, operator, value(s), colour or gradient, highlight row. Add/Update.
     - new
   * - FM18
     - Column format
     - Column header menu
     - Number style, separators, decimals, prefix/suffix, currency, date style, alignment, wrap, link.
     - reuse (Column Display Settings) + extend
   * - FM19
     - Model editor (tabs: Source, Fields, Metrics, Segments, Folders, Settings, Usage)
     - Model open, "Edit model"
     - Source (table/view/query), fields grid (label, type, semantic type, visibility, format),
       metrics grid, segments, cache, certification, usage list. Save, Cancel.
     - new (extends BI models tool)
   * - FM20
     - Field display mapping
     - Model fields
     - Original value to label table. Save.
     - new
   * - FM21
     - Metric editor
     - Model or Metrics area
     - Name, definition, format, default grain, dimensions to offer, description.
     - new
   * - FM22
     - Segment editor
     - Model editor
     - Name, description, filter builder, revision note.
     - new
   * - FM23
     - Parameter and variable settings
     - SQL query, dashboard filter
     - Type, label, widget, required, default, value source.
     - reuse (SQL parameter binding) + extend
   * - FM24
     - Value source
     - Filter and variable settings
     - Source: field, model or query (value and label columns), custom list.
     - new
   * - FM25
     - Snippet
     - SQL Editor
     - Name, folder, SQL.
     - reuse
   * - FM26
     - Add card picker
     - Dashboard designer
     - Search, collection tabs, new question here.
     - new
   * - FM27
     - Text / heading / link / iframe card editor
     - Dashboard designer
     - Markdown with preview; link target; iframe URL (allow-listed).
     - new
   * - FM28
     - Tab manager
     - Dashboard designer
     - Add, rename, reorder, duplicate, delete with consequences.
     - new
   * - FM29
     - Filter configuration
     - Dashboard designer, filter bar gear
     - List with add/remove/order; per filter Settings (type, label, source, defaults, required,
       single/multiple, dependency) and Scoping tabs.
     - new
   * - FM30
     - Filter mapping grid
     - Filter configuration
     - Per card: mapped field or parameter, status, auto-connect.
     - new
   * - FM31
     - Click behaviour
     - Card settings
     - Cross-filter, highlight, go to target, none; value mapping.
     - new
   * - FM32
     - Card settings
     - Dashboard designer
     - Title, description, visualisation override, hide if empty, extra series.
     - new
   * - FM33
     - Dashboard properties
     - Header menu
     - Title, slug, owners, certification, tags, refresh, theme choice.
     - new
   * - FM34
     - Refresh interval
     - Viewer header
     - Interval choices, pause when hidden, save for me or for everyone.
     - new
   * - FM35
     - Unsaved changes / leave guard
     - Any designer close
     - Discard, Save, Keep editing; names what will be lost.
     - reuse
   * - FM36
     - Save conflict / overwrite
     - Save with a newer accepted version
     - SBN diff of base vs active; take theirs, keep mine, record in notes.
     - reuse (design store)
   * - FM37
     - Drill to detail
     - Chart context menu
     - Underlying rows grid with search and paging. Close.
     - reuse (grid)
   * - FM38
     - Drill by
     - Chart context menu
     - Dimension choice, result chart, breadcrumb back, open in question.
     - new
   * - FM39
     - View query
     - Chart menu
     - Read-only SQL with parameters, copy, open in SQL Editor.
     - reuse
   * - FM40
     - Export / download
     - Chart and dashboard menus
     - Format, formatted vs raw, scope (this view, all data).
     - reuse
   * - FM41
     - Share link
     - Share menu
     - Link with filters; copy; email.
     - new
   * - FM42
     - Publish (public link / embed / dashboard server)
     - Share menu
     - Mode, allowed domains, locked parameters, appearance, identity, device tokens, preview, publish and revoke.
     - new (reviewed switch)
   * - FM43
     - Alert
     - Question menu
     - Condition, goal, schedule, recipients, channel, one-time, send now.
     - new
   * - FM44
     - Subscription / report
     - Dashboard or chart menu
     - Content format, filters, schedule and timezone, recipients, skip if empty, attachments, grace, send now.
     - new
   * - FM45
     - Schedule editor
     - Alert, subscription
     - Frequency, time, weekday, cron with plain-language preview, timezone.
     - new
   * - FM46
     - Run log
     - Alert and report lists
     - State, scheduled, started, duration, value, error.
     - new
   * - FM47
     - Import bundle
     - Navigator, File menu
     - File (Superset ZIP, Metabase export, SBN), target collection, mapping of sources, loss report. Import as Draft.
     - new
   * - FM48
     - Export bundle
     - Item menu
     - Items and dependencies, format SBN.
     - reuse (design store)
   * - FM49
     - Source picker
     - Question, model
     - Data Explorer tree with search and recents.
     - reuse
   * - FM50
     - AI draft assistant (optional)
     - TiB group AI
     - Prompt, shows existing matches first, returns a draft to review.
     - new (optional)
   * - FM51
     - Caching settings
     - Application Settings
     - Default policy, per source, duration/schedule, clear cache.
     - new
   * - FM52
     - Preferences for BI
     - Application Settings
     - Default window, density, default chart colours, default filter behaviour.
     - new
   * - FM53
     - Access request / no permission
     - Any gated action
     - Message with who can grant; no action.
     - reuse
   * - FM54
     - Event / annotation
     - Chart menu
     - Name, date range, description, icon, layer.
     - deferred with B13

4. Cross-cutting patterns adopted
----------------------------------

* **Same list view everywhere** (B02): table or card, sort, filter chips,
  bulk-select bar, empty state with call to action, "no results match" state.
* **Inline editing** of titles and descriptions in place, with the dirty marker.
* **Popover pickers** for columns, operators and dates; the picker has search and
  recents.
* **Typed errors**: a query error card has a short reason, expandable detail
  and the action (open in SQL Editor).
* **Undo** after removal inside a designer; **Revert** from version history.
* **Cancel is real**: leaving a designer with changes asks first (FM35).
* **Disabled with a reason**, never hidden when only the permission or version is missing.
* **Drag and drop** (cards, filters, columns, items to collections) with a keyboard
  alternative for each.

5. What the donors do that ScratchBird Studio deliberately does not
-------------------------------------------------------------------

* No second user, authentication or connection manager inside BI (J01, J02, C01).
* No write-back actions in the first release (G16).
* No free CSS, raw metadata JSON or free HTML templates (F10, G13, J08).
* No data movement or table persistence from BI (C14, C17).
* No right-click as the only way to reach a function (Metabase has no context
  menu; Superset uses one for chart drill). BI offers a click menu on marks and
  a keyboard path.
* No emulation of an engine feature the connected engine lacks.

6. Gaps and unverified items to settle before building
--------------------------------------------------------

* Exact operator lists, defaults and validation rules in both products were
  inferred from strings; nothing here defines our rules. The BI specification sets them.
* Per-driver connection fields (not needed: Data Sources owns them).
* Metabase AI features and several plugin-adjacent items could not be confirmed as
  open-edition features.
* Superset's filter sets and Metabase's embedding theme editor were not found or
  not read.
* Responsive and right-to-left behaviour were not verified in either product.

7. How this feeds the next documents
-------------------------------------

* The ID columns (A01 ... J14, FM01 ... FM54) are referenced by
  :doc:`analytics_ui_specification` so every menu, TiB control and surface traces back
  to a donor function or an owner decision.
* Mockups (``design_assets/analytics/``) show the surfaces that carry the most
  forms: library, question designer, chart settings, dashboard viewer and
  designer, model editor, filter configuration, alert and publish dialogs.

8. Excluded as enterprise-only (Metabase)
------------------------------------------

Branding, SAML/JWT/OIDC/SCIM and multi-factor sign-in, tenants, row and column
sandboxes, impersonation, remote Git sync, library and published tables,
dependency graph and diagnostics, schema viewer, data apps, Python transforms,
content verification, group managers and application permissions, audit and
usage analytics, session management, content translation, custom
visualisations, per-item caching and editable tables. These were not reviewed;
ScratchBird Studio decides its own scope for similar needs from its own requirements.
