# Getting started

This page takes you from nothing to your first query in ScratchBird Studio (Studio for short).

> **Alpha 0.4 is not released yet and there are no installers.** For now you build Studio from its source. That part is technical; ask someone who builds software if you are unsure. Once Studio is running, the rest of this page needs no programming.
>
> The pictures were taken before the application changed its name, so they show **ScratchRobin**. Some screens have changed a little since.

## 1. Get Studio running

**First, build it.** The [developer setup guide](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/DEVELOPER_SETUP.md) has step-by-step instructions for Windows, macOS and Linux.

**Then, if you like, start the demo (Linux, or Windows with WSL2).** It starts Studio with small sample databases already in it. Most of those run in Docker, so Docker must be installed:

```bash
bash tools/development/demo.sh up
```

It opens Studio in its own window and prints the values to sign in with. To use a web browser instead, add `--mode web`; it then prints the address to open.

## 2. Sign in

Studio keeps your saved connections in an encrypted store of its own. The first screen asks you to unlock it.

![The sign-in screen](images/01-sign-in.png)

Fill in **User name**, **User password** and **Database key**, choose your language, and press **Sign in**.

- **The first time**, you choose all three yourself. Write them down somewhere safe: resetting a forgotten password by e-mail is not finished.
- **In the demo**, use the values it printed.

## 3. Find your way around

![The main window](images/02-main-window.png)

- The **left bar** has one button for each of the seven modules: Data Navigator, Analytics, Project Manager, Health Reporter, Reporting, Data Developer, and Design & Planning.
- The **Applications** menu lists the modules, and each one opens a list of its tools. The SQL Editor, ERD & Data Modelling, the Cube Designer, the Screen Mesh Designer and Schema Comparison are opened from here or from the Home page of their module.
- **EN** changes the language, the **colour** button changes the colour scheme, and **Light / Dark** switches the look.

![The Applications menu](images/03-applications-menu.png)

## 4. Connect to a database

1. Open the **Data Navigator** (the first module button in the left bar, with a picture of a database). It starts at **Connectors**.
2. If the kind of database you want is not listed, press **Database Engines (On / Off)…** and switch it on. At a first start most kinds are switched off.
3. Beside the kind of database, press **Register…**.
4. Fill in the form: a name you will recognise, then the server, port and user for a server, or the file for SQLite and DuckDB.
5. Tick **Connect now** if you want to connect straight away, and press **Register**.

![Registering an SQLite file](images/05-register-connection.png)

The form cannot test a connection before you register it.

**MySQL and MariaDB** do not list their databases by themselves yet. Right-click the server and choose the **Register existing … database** entry for each one.

## 5. Look at your data

Click the database in the tree. Studio opens a **dashboard** for it, with its size, its health and other figures that the database can report.

![A database dashboard](images/07-database-dashboard-sqlite.png)

Open the database's folders (**Tables**, **Views** and so on) and **right-click** a table for what you can do with it.

![The right-click menu on a table](images/08-table-context-menu.png)

Choose **Browse data** to see the rows.

![The data viewer](images/09-data-viewer.png)

**PostgreSQL is different for now.** It still opens an older tree with older menus, and **Browse data** there opens the older Query Tool with the query written for you; press its run button to see the rows. To use the newer screens, right-click the server and choose **Browse with the provider tree**.

## 6. Run your first query

1. In the Data Navigator, open your database, so that it is connected.
2. Open the **SQL Editor** from the Applications menu.
3. Choose your database in the **Connection** list. It lists only open connections.
4. Type a query and press **Ctrl+Enter** or **F9**.

![A query and its result](images/10-sql-editor.png)

After the query runs, the editor may show only the result. Press **SQL + Data** to see both.

Check the **connection name** and the **row limit** before you run anything that changes data. The connection is shown at the bottom of the window.

## Where next?

- Take the **[tour](A-tour-of-ScratchBird-Studio)**.
- Build charts and dashboards in **[Analytics](Analytics)**.
- If something is not working, see **[Troubleshooting](Troubleshooting)**.

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
