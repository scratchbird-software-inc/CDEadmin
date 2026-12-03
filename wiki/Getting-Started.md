# Getting started

This page takes you from nothing to your first query. You will need about half an hour.

> **Alpha 0.4 note (3 December 2026).** Alpha 0.4 is not released yet, and ready-made installers are not published, so for now you start Robin from the source or the demo script. That part is a little technical; ask a colleague who builds software if you are unsure. Once Robin is running, everything below needs no programming.

## 1. Get Robin running

**The easy way (Linux or Windows with WSL2): the demo.** It starts Robin with small sample databases already in it, so you have something to look at:

```bash
bash tools/development/demo.sh up
```

When it finishes it prints an address (like `http://127.0.0.1:5051/`) and the sign-in details for the demo.

**Your own build.** The [developer setup guide](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/DEVELOPER_SETUP.md) has step-by-step instructions for Windows, macOS and Linux.

## 2. Sign in

Robin keeps your saved connections in a small encrypted store of its own. The first screen asks you to unlock it.

![The sign-in screen](images/01-sign-in.png)

Type your **user name**, **password** and **database key**, and choose your language. The demo prints the values to use.

## 3. Find your way around

![The main window](images/02-main-window.png)

- The **left bar** has one button for each application: the Data Navigator, ERD & Data Modelling, Cube Designer, Analytics, Screen Mesh Designer, Schema Comparison and Project Explorer.
- The **Applications** menu lists them all, with a line about each. The list is still changing: the applications are being gathered into modules (Analytics is the first to be finished), so names and places may move before Alpha 0.4.
- **EN** changes the language, the **colour** button changes the colour scheme, and **Light / Dark** switches the look.

![The Applications menu](images/03-applications-menu.png)

## 4. Connect to a database

1. Open the **Data Navigator** (the eye button).
2. Under **Connectors**, choose the kind of database and press **Register…**.
3. Fill in the form: a name you will recognise, the host (or the file, for SQLite and DuckDB), the port, and your account.
4. Press **Register**. Tick **Connect now?** if you want to connect straight away.

![Registering a PostgreSQL server](images/05-register-connection.png)

**Your password stays yours.** Passwords are stored in the encrypted store and are used only for the connection they belong to.

## 5. Look at your data

Click the database in the tree. Robin opens a **dashboard** for it: how big it is, whether it is healthy, and how that has changed.

![A database dashboard](images/07-database-dashboard-sqlite.png)

Open the database's folders (**Tables**, **Views** and so on) and **right-click** a table for what you can do with it.

![The right-click menu on a table](images/08-table-context-menu.png)

Choose **Browse data** to see the rows.

![The data viewer](images/09-data-viewer.png)

## 6. Run your first query

1. Open the **SQL Editor** from the Applications menu.
2. Choose your database in the **Connection** list (click the list to open it).
3. Type a query and press **Ctrl+Enter** (or the round play button).

![A query and its result](images/10-sql-editor.png)

Check the **connection name** and the **row limit** before running anything that changes data. Robin shows you the connection it will use at the bottom of the window.

## Where next?

- Take the **[tour](A-tour-of-ScratchRobin)**.
- Build charts and dashboards in **[Analytics](Analytics)**.
- If something is not working, see **[Troubleshooting](Troubleshooting)**.

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
