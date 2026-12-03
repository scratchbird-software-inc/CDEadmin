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

![Register a connection](images/05-register-connection.png)
**Register a connection.** Each kind of database has its own form, with the fields that database really uses.

![A database dashboard](images/07-database-dashboard-sqlite.png)
**A database dashboard.** Size, health and history at a glance. The history is kept so you can see how things change.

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

![A dashboard](images/17-analytics-dashboard.png)
**A dashboard** puts several charts together with filters. *(In this build the charts are small inside their cards; we know, and are fixing it.)*

## Designers

![The ERD designer start page](images/30-erd-start.png)
**ERD & Data Modelling** lists your data models; start a new one or import SQL, DBML or a live catalog.

![A finished diagram: the Frappe Books sample](images/31-erd-frappe-books.png)
A finished model: **Frappe Books**, read from a SQLite database, with its tables, columns, keys and relations shown at each modelling level.

![The Cube Designer](images/27-cube-designer.png)
**Cube Designer** builds the dimensions and measures behind a cube.

![The Screen Mesh Designer](images/28-screen-mesh-designer.png)
**Screen Mesh Designer** sketches screens as wireframes and links them to your data.

## Make it yours

![Dark mode](images/19-dark-mode.png)
**Dark mode** and a choice of colour schemes, and Robin can show its screens in several languages.

![Settings](images/20-settings.png)
![Preferences](images/29-preferences.png)
**Preferences** hold appearance, colour themes, fonts and keyboard shortcuts.

The **gear** at the bottom left opens **Configure**, the same settings as Preferences. Robin sizes its text and buttons to your window: at 1280 × 800 or larger it is full size, and in a smaller window it shrinks to fit.

## Not yet in this tour

Pictures of a cube and a screen mesh at work, and the dashboards for other database engines, will be added once the demo has content for them.
