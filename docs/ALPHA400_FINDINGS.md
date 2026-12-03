# Problems found while preparing the Alpha 400 documentation and screenshots

Started 2026-12-03 while driving the running demo at 1024x768 to take screenshots. These are observations to come back and fix; none has been fixed yet, and none is a judgement on priority.
Each item says where it was seen and what was expected. "Doc" items concern the README, website and wiki themselves. Add to the end; do not renumber.

## Documentation and naming

1. **Version disagreement.** `web/version.py` and the README say `0.325-alpha`; the wiki Home says `0.1.0-dev`. The sign-in page says "Alpha 0.325" and "ALPHA 0.325". Alpha 400 needs one decision on the string and every place that shows it (docs-only was chosen for now).
2. **Provider-profile count disagrees.** README says 27 provider profiles; the website says 26. 24 engine folders exist under `ui_descriptors`. No document should quote a count that is not generated.
3. **Wiki and website are developer-flavoured** (provider, endpoint, qualification, DDN) and refer to the project as "under development" without saying what a person can do with it.
4. **Release downloads are unknown.** `pkg/` says "not yet approved for release signing", so the README cannot point to an installer for Alpha 400. Needs the real download location or an honest "build from source" path.

## Demo and build

5. **The built frontend was stale.** `web/pgadmin/static/js/generated/app.bundle.js` predated most phase 3 to 7 work (it had none of the delivery screens). `demo.sh restart` does not rebuild it, so a reviewer sees old screens without any warning. Needs a staleness check on start, or a rebuild step in the demo script.
6. **`seed-bi` reports problems:** "DuckDB columns: customers has no columns or does not exist" and "BI jobs cannot read DuckDB results yet (they are columnar)". The second is out of date (phase 3 added a DuckDB adapter), so the seeded job leaves out its second connection and the cross-connection join the spec describes.
7. **Registered servers in the demo are uneven.** PostgreSQL `localhost` shows a red cross (not connected) while its engine is running; MariaDB, MySQL and DuckDB have no registered server although MariaDB and MySQL engines are up.
8. **Build noise:** Babel deoptimises `cdeadmin_ui/i18n/ui_catalogs.js` (over 500 KB) and webpack finishes "with 2 warnings"; the build takes about 5 minutes.

## Interface (seen at 1024x768)

9. **Top menu wraps** in Analytics: "Library, Edit, View, Dashboard, Share & Deliver, Applications, Window" fill the bar and "Help" drops to a second line, pushing the work area down.
10. **Content is clipped on the right** in the Data Navigator object dashboard (for example the "Database File Size" card and the "Table Columns" grid run off the edge of the panel) when the left drawer is open.
11. **Raw tab titles.** The data viewer tab is titled `data: ["table","main","customers"]` (a JSON array), and the SQL session tab `sql: cdeadmin_demo.sqlite`. Should read like "customers (data)".
12. **SQL Editor is hard to start.** It opens with "No connection selected" and "Connect to a database in the explorer to select its connection", but selecting the database in the explorer does not bind it. The connection has to be chosen in the dropdown, whose list only appears after clicking it. A person new to it will think nothing is connected.
13. **SQL Editor layout after Run.** Running a query opens a second tab ("sql: ...") whose editor panel is hidden; only the Messages panel shows until Workspace & Panels is toggled. The first and the second editor tab are easy to confuse.
14. **Poor SQL error text.** A failed query showed only "OperationalError" (and a line:column button) with no message such as "no such column". The native error text is the thing a person needs.
15. **Tabs and navigators multiply.** Opening an application again creates "Data Navigator #3 / #4", "Analytics #2", "ERD & Data Modelling #2", and each new navigator resets its tree to collapsed. Expected: focus the existing one.
16. **ERD left panel is titled "Project Explorer"** inside the ERD & Data Modelling application, and its empty-state text refers to a "sample 4-level schema" the dialog did not apply (see 17).
17. **ERD "New data model" template did not apply.** Choosing "Sample Four-Level Operations Schema" in the Starter template dropdown: the option was listed but could not be clicked (the click timed out), and keyboard selection left "Blank Conceptual Whiteboard". The model was created empty ("0 diagnostics"). May be a pointer-events/overlay fault or an automation limit: needs a manual check.
18. **Schema Comparison shows raw JSON.** "Options (JSON)" is a visible control, against the rule that no raw JSON is a user-facing control; an "empty" badge also sits above the setup form without explanation.
19. **Navigator tree items have no accessible name.** `getByRole('treeitem', {name: ...})` found nothing; items had to be found by their text. Screen readers will announce nothing useful.
20. **A menu label also exists as a hidden tooltip**, so a text search for "Data Navigator" resolves to the tooltip element first. Minor, but it breaks scripted and assistive use.
21. **The Analytics dashboard viewer is hard to find.** In a job, clicking a dashboard row only highlights it; the Dashboard menu and the Display tab offer New, Edit and Remove only. The viewer does exist, but it renders inline *below* the datasource, display and dashboard tables, so a person has to scroll a long page to meet it, with nothing saying so. Expected: an obvious "Open dashboard" action, or the viewer shown first.
22. **Every chart card carries its own toolbar** (Fit, minus, plus, Export SVG) and two underlined links ("Show as a data table", "Show rows") that wrap onto two lines each at card width; with 12 cards this is visually heavy and hides the charts.
23. **Dashboard charts are small and clipped inside their cards (seen in "Sales overview", full screen, 1024x768).** Each chart is drawn as a miniature on a dotted canvas inside its card: the bar chart is cut off at its bottom edge, the KPI cards show a tiny number in a corner, labels are unreadable, and the card does not use its own area. Every card also shows "0 diagnostics" (a developer label) and a Fit/minus/plus/Export SVG toolbar. This is the first thing a new user of Analytics sees; it does not look release-ready. Likely cause to check: the tiled canvas scales the widget to the scene instead of the card (`RobinTiledCanvas.jsx`), so the host-drawn marks added in phase 5 are not given the card's size.
24. **Dark mode: a selected table row is unreadable.** In the Analytics job page the selected dashboard row ("Sales overview") keeps the light-blue selection background while its text turns near-white, so it cannot be read. The selection colour is not themed (look for `--sr-surface-selected` or the row style used by the Analytics tables).
25. **A stray "Screen size" label remains** at the bottom of the Analytics panel after leaving Presentation and Full screen (visible in dark mode near the bottom right of the dashboard table).
26. **The command palette (Ctrl+K) lists the wrong commands in Analytics.** Opened from an Analytics job it offers "Primary Surface, Secondary Split Pane, Data Grid View, Fields List, SQL Source, Visual SQL Builder, DDL Metadata, Metrics & Plan, Mini-Forms": the SQL/data surface commands, none of the Analytics actions (New job, New display, Alerts and subscriptions, ...).
27. **The Settings button and the gear are different things.** The top "Settings" button and the bottom-left gear are both labelled Settings; the gear opens a small menu (Application Settings, Global Settings). Not clear which is which for a new user.

## Screenshots: taken, to retake, still to take

**Taken (16, at 1024x768, in `docs/screenshots`, copied by `tools/sync_doc_images.py` into `wiki/images` and `website/assets/screenshots`):** 01 sign-in, 02 main window, 03 Applications menu, 05 register a connection, 07 database dashboard (SQLite), 08 table right-click menu, 09 data viewer, 10 SQL editor, 12 schema comparison setup, 13 Project Explorer, 15 Analytics library, 16 Analytics job, 17 Analytics dashboard, 18 command palette, 19 dark mode, 20 settings menu.

**Retake after a fix:** 17 (dashboard: finding 23, charts clipped); 19 (dark mode: finding 24, unreadable selected row; also use a screen without it); 02 (the main window is an empty "User Dashboard"; retake with something on it); 20 (the settings shot shows a menu, not a settings page).

**Still to take (the full tour of about 40 was chosen; 16 are done):**
- Data Navigator: the connector list ("Enabled Database Connectors"); the tree expanded for Firebird and PostgreSQL; database dashboards for Firebird and PostgreSQL; a table's columns and constraints.
- SQL editor with autocomplete, with an explain/plan, and with history.
- ERD & Data Modelling with a real diagram (use a table's "To Diagram"; finding 17 blocks the sample template), Cube Designer with a cube, Screen Mesh Designer with a mesh, Schema Comparison with a finished comparison and its change plan, Project Explorer with a project.
- Analytics: the display editor, the query builder (stages, windows, expressions), a dashboard in the designer, Deliver (alerts and subscriptions dialog, switch-on confirmation, history), Embeds, Dashboard server and devices, AI draft, Share, Convert earlier BI designs (Check), notifications.
- Preferences (colour schemes, typography), a second language (for example French), the other workspaces listed in the Applications menu (Data Lineage, Data Quality, Data Contract Manager, ETL and CDC Designer, Replication Topology, Distributed Tracing, Migration Planning, API Designer, ML & Vector, AI Assistant, AI Interface, Discovery Intelligence), and the Help menu.
- For each, check that what is shown is working: the Deliver, Embed, Dashboard-server and AI screens have **never been seen in the running application** (only tested in code).

## Documents still to do

- Four wiki pages are still written for a technical reader: Engine-Workflows, Schema-Review, Dashboards-and-Monitoring, SQL-History-and-Saved-Work (the Home page says so). Development-and-Qualification is for developers and can stay.
- The website's "Family marks" section and footer are unchanged from before and still describe the earlier "CDE Admin / development project" wording.
- Download links, a release-notes page for Alpha 400, and a short "who is this for" page.
- Nothing has been published. The README, `website/` and `wiki/` changes, the screenshots and this file are uncommitted in the working tree; publishing to `gh-pages` and the GitHub wiki waits for your word.

