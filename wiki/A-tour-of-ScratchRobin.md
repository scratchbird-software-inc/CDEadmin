# A tour of ScratchRobin

Every picture below is the real application at a normal screen size (1280 × 1024).

## The window

| | |
| :--- | :--- |
| ![Sign in](images/01-sign-in.png) **Sign in.** Unlock your saved connections. | ![Main window](images/02-main-window.png) **The main window.** Applications on the left, your work in the middle. |

![The Applications menu](images/03-applications-menu.png)
**The Applications menu** lists every tool with a one-line description. Press **Ctrl+K** for the **command palette**, which finds any action by typing a few letters:

![The command palette](images/18-command-palette.png)

## Connecting and exploring

![Database connectors](images/32-connectors.png)
**Connectors.** The Data Navigator lists the kinds of database Robin can reach; **Register…** adds a connection to one.

![Register a connection](images/05-register-connection.png)
**Register a connection.** Each kind of database has its own form, with the fields that database really uses.

![A database dashboard](images/07-database-dashboard-sqlite.png)
**A database dashboard.** Size, health and history at a glance. The history is kept so you can see how things change.

![A Firebird dashboard](images/47-firebird-database-dashboard.png)
![A PostgreSQL dashboard](images/46-postgresql-server-dashboard.png)
**PostgreSQL** shows uptime, connections, cache hit rate and charts of how they change.

![A MariaDB dashboard](images/48-mariadb-database-dashboard.png)
**MariaDB** shows its buffer-pool hit rate, connections, character set and database size.

![A MySQL dashboard](images/49-mysql-database-dashboard.png)
**MySQL** has its own dashboard in the same style.

**Each database shows what it really measures.** This Firebird dashboard has the engine version, allocated space, transaction gap, cache hit rate and charts of how they change.

![A table's right-click menu](images/08-table-context-menu.png)
**Right-click a table** to edit it, browse its data, draw it in a diagram, generate its SQL, or run maintenance.

## Working with data

![The data viewer](images/09-data-viewer.png)
**The data viewer** shows real rows. Sort, page, search and (where the table allows it) edit; changes wait for you to save them. The bar at the bottom says how many rows were fetched, how long it took, and whether changes are staged.

![The SQL editor](images/10-sql-editor.png)
**The SQL editor** colours your query and shows the result underneath. Each connection gets its own session.

## Designing and comparing

![Schema comparison](images/12-schema-comparison.png)
**Schema Comparison** shows what differs between two databases, two saved designs, or a database and a design, so you can review a change before it is made.

![Project Explorer](images/13-project-explorer.png)
**Project Explorer** keeps related work together: queries, diagrams and notes, and can keep them under version control.

## Analytics

![The Analytics library](images/15-analytics-library.png)
**The Analytics library** lists your jobs and where each one is in its life: *WIP*, *DRAFT*, *PENDING* or *APPROVED*.

![A job](images/16-analytics-job.png)
**A job** says which databases it reads and which data sources it uses (and whether each is live or a stored copy).

![The display editor](images/41-analytics-display-editor.png)
**The display editor** sets a chart's data, type and options: sort order, colour, goal lines, number formats and what a click does.

![The join builder](images/43-analytics-join-builder.png)
**The join builder** combines two stored data sources, and writes the query for you once the join is complete.

![New datasource](images/42-analytics-new-datasource.png)
**A new data source** can be a table, a view, a stored procedure or a local table.

![A dashboard](images/17-analytics-dashboard.png)
**A dashboard** puts several charts together with filters. *(In this build charts do not yet fill their cards; the funnel is the smallest. We know, and are fixing it.)*

## Designers

![The ERD designer start page](images/30-erd-start.png)
**ERD & Data Modelling** lists your data models; start a new one or import SQL, DBML or a live catalog.

![A finished diagram: the Frappe Books sample](images/31-erd-frappe-books.png)
A finished model: **Frappe Books**, read from a SQLite database, with its tables, columns, keys and relations shown at each modelling level.

![The Cube Designer](images/27-cube-designer.png)
**Cube Designer** builds the dimensions and measures behind a cube.

![A cube made from a table](images/50-cube-designer-bi-sales.png)
Right-click a table and choose **New cube from this table…** and Robin starts a cube for you: here the *Bi Sales Cube*, with the table as its fact source and a row-count measure.

![The Screen Mesh Designer](images/28-screen-mesh-designer.png)
**Screen Mesh Designer** sketches screens as wireframes and links them to your data.

![A screen mesh made from a table](images/51-screen-mesh-bi-sales.png)
**New screen mesh from this table…** sketches a screen for a table: a filter box, a Refresh button and a grid of the table's columns.

## Other workspaces

![Data Lineage](images/37-data-lineage.png)
**Data Lineage** traces where data comes from and goes to.

![Data Quality](images/38-data-quality.png)
**Data Quality** holds rules and checks for your data. In Alpha 0.4 these workspaces open empty until you give them a scope or rules.

## Make it yours

![Choosing a language](images/33-language-menu.png)
**Language.** Robin can show its screens in 15 languages, and you can switch without restarting.

![Robin in French](images/34-french.png)

![Colour schemes](images/35-colour-scheme-menu.png)
**Colour schemes.** Ten built in, light and dark, including high-contrast ones.

![Nordic Frost](images/36-colour-scheme-nordic-frost.png)

![Dark mode](images/19-dark-mode.png)
**Dark mode** and a choice of colour schemes, and Robin can show its screens in several languages.

![Settings](images/20-settings.png)
![Preferences](images/29-preferences.png)
**Preferences** hold appearance, colour themes, fonts and keyboard shortcuts.

The **gear** at the bottom left opens **Configure**, the same settings as Preferences. Robin sizes its text and buttons to your window: at 1280 × 800 or larger it is full size, and in a smaller window it shrinks to fit.

## Not yet in this tour

The other workspaces such as Data Contract Manager, CDC Designer, Distributed Tracing and Migration Planning, are left out for now: they open empty, or still show unfinished screens.

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
