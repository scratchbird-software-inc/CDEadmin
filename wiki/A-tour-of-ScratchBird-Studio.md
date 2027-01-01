# A tour of ScratchBird Studio

Every picture below shows the real application at a normal screen size (1280 × 1024). They were taken on 31 December 2026 with sample data. ScratchBird Studio (Studio for short) is unfinished; where a screen does less than its picture suggests, the text says so.

## The window

| | |
| :--- | :--- |
| ![Sign in](images/01-sign-in.png) **Sign in.** Unlock your saved connections. | ![Main window](images/02-main-window.png) **The main window.** The modules on the left, your work in the middle. |

The left bar has seven modules: **Data Navigator**, **Analytics**, **Project Manager**, **Health Reporter**, **Reporting**, **Data Developer**, and **Design & Planning**.

![The Applications menu](images/03-applications-menu.png)
**The Applications menu** lists the seven modules, and each one opens a list of its tools. Some entries are switched off for everyone in this build. Press **Ctrl+K** for the **command palette**, which finds an action by typing a few letters. It does not list every action yet.

![The command palette](images/18-command-palette.png)

## Connecting and exploring

![Database connectors](images/32-connectors.png)
**Connectors.** The Data Navigator lists the kinds of database that are switched on. **Register…** adds a connection to one. Six kinds are supported for Alpha 0.4; see [the six databases at a glance](https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/data-engine-manager.html#engines).

![Register a connection](images/05-register-connection.png)
**Register a connection.** Each kind of database has its own form. This one is for an SQLite file.

![A database dashboard](images/07-database-dashboard-sqlite.png)
**A database dashboard** shows size, health and other figures. This one is for SQLite.

![A Firebird dashboard](images/47-firebird-database-dashboard.png)
**Firebird** shows the engine version, allocated space, transaction gap and cache hit rate.

![A PostgreSQL dashboard](images/46-postgresql-server-dashboard.png)
**PostgreSQL** shows uptime, connections and cache hit rate.

![A MariaDB dashboard](images/48-mariadb-database-dashboard.png)
**MariaDB** shows its buffer-pool hit rate, connections, character set and database size.

![A MySQL dashboard](images/49-mysql-database-dashboard.png)
**MySQL** has its own dashboard in the same style.

The charts show what was measured while Studio was running. [Dashboards and monitoring](Dashboards-and-Monitoring) explains what is kept.

![A table's right-click menu](images/08-table-context-menu.png)
**Right-click a table** to edit it, browse its data, draw it in a diagram, generate its SQL, or run maintenance. The entries differ from one kind of database to the next, and PostgreSQL still opens an older menu.

## Working with data

![The data viewer](images/09-data-viewer.png)
**The data viewer** shows a table's rows, and lets you edit them where the table allows it. Changes wait for you to save them. **Sorting, searching and exporting work only on the rows already fetched**, which may not be the whole table, even where the screen says the server did the work. The bar at the bottom says how many rows were fetched.

![The SQL editor](images/10-sql-editor.png)
**The SQL editor** colours your query and shows its result. Each editor uses one connection. See [The SQL editor, history and saved work](SQL-History-and-Saved-Work).

## Designing and comparing

![Schema comparison](images/12-schema-comparison.png)
**Schema Comparison** shows what differs between two databases, or between a database and a saved copy of its structure. It has been checked on SQLite and DuckDB only, and its options do not change the result yet.

![Project Explorer](images/13-project-explorer.png)
**Project Explorer** (**Project Assets** in the menu) makes projects and lists what is in them: queries, diagrams and notes. It cannot open every item yet. It does not use Git itself; Git is in **Data Developer**, under **Source control**.

## Analytics

![The Analytics library](images/15-analytics-library.png)
**The Analytics library** lists your jobs and where each one is in its life: *WIP*, *DRAFT*, *PENDING* or *APPROVED*.

![A job](images/16-analytics-job.png)
**A job** says which databases it reads and which data sources it uses, and whether each is live or a stored copy.

![The display editor](images/41-analytics-display-editor.png)
**The display editor** sets a chart's data, type and options: sort order, colour, goal lines, number formats and what a click does.

![The join builder](images/43-analytics-join-builder.png)
**The join builder** combines two stored data sources, and writes the query for you.

![New datasource](images/42-analytics-new-datasource.png)
**A new data source** can be a table, a view, a procedure or a query. A local table can be defined, but there is no screen for putting rows in it yet.

![A dashboard](images/17-analytics-dashboard.png)
**A dashboard** puts several charts together with filters. Some charts are drawn smaller than their cards, and totals may cover only part of the data. [Analytics](Analytics) lists the limits.

## Designers

![The ERD designer start page](images/30-erd-start.png)
**ERD & Data Modelling** lists your data models. Start a new one, or import SQL, DBML or a live database.

![A finished diagram: the Frappe Books sample](images/31-erd-frappe-books.png)
A model read from a SQLite database: **Frappe Books**, with its tables, columns, keys and relations. Studio keeps every saved version of a model. The buttons that export a model to a file do not write one yet.

![The Cube Designer](images/27-cube-designer.png)
**Cube Designer** describes the dimensions and measures behind a cube.

![A cube made from a table](images/50-cube-designer-bi-sales.png)
Right-click a table and choose **New cube from this table…** and Studio starts a cube for you: here the *Bi Sales Cube*, with the table as its fact source and a row-count measure. Check the database kind it writes down: this cube was made from a SQLite table and says PostgreSQL.

![The Screen Mesh Designer](images/28-screen-mesh-designer.png)
**Screen Mesh Designer** sketches screens as wireframes. A link to your data is typed as text for now, and an element cannot be changed after it is placed.

![A screen mesh made from a table](images/51-screen-mesh-bi-sales.png)
**New screen mesh from this table…** sketches a screen for a table: a filter box, a Refresh button and a grid of the table's columns.

## Other workspaces

![Data Lineage](images/37-data-lineage.png)
**Data Lineage** draws where data comes from and goes to, but only from events that you paste in. It does not read them from a database yet, and what you paste is lost when the page reloads.

![Data Quality](images/38-data-quality.png)
**Data Quality** lets you write rules for your data. It is not connected to any database yet, so it cannot run them, and the rules are lost when the page reloads.

Three more modules have working parts and no pictures here yet:

- **Data Developer** compares, changes and moves data structures, and keeps them in Git. It is the only module we have tried from start to end in a browser.
- **Reporting** and **Project Manager** can be opened and used in part.
- **Health Reporter** gathers information about how your servers are doing. Much of it is still to be built.

Several other screens, such as the CDC, Data Contracts, API and Tracing screens, can be opened but are only partly built.

## Make it yours

![Choosing a language](images/33-language-menu.png)
**Language.** Studio can show its screens in 15 languages, and you can switch without restarting. A speaker of each language has not reviewed the translations yet.

![Studio in French](images/34-french.png)

![Colour schemes](images/35-colour-scheme-menu.png)
**Colour schemes.** Ten are built in, light and dark, including high-contrast ones.

![Nordic Frost](images/36-colour-scheme-nordic-frost.png)

![Dark mode](images/19-dark-mode.png)
**Dark mode** is one button away.

![Settings](images/20-settings.png)
![Preferences](images/29-preferences.png)
**Preferences** hold appearance, colours, fonts and keyboard shortcuts. Not every setting has an effect yet: the text size, for example, does not change every label.

The **gear** at the bottom left opens **Configure**, the same settings as Preferences. Studio sizes its text and buttons to your window. At 1280 × 800 or larger it is full size, and in a smaller window it shrinks to fit.

The figures for each module are in the README, under [What works today](https://github.com/scratchbird-software-inc/ScratchBird-Studio#what-works-today).

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
