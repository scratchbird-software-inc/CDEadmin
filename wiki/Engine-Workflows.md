# Working with different databases

ScratchBird Studio (Studio for short) can talk to several kinds of database, and each kind keeps its own rules. This page explains what that means when you use it.

![The database kinds Studio offers](images/32-connectors.png)

## Studio follows the database you pick

When you choose a database, Studio changes to match it:

- the **SQL editor** uses that database's own language;
- the **tree** on the left shows the kinds of things that database has: a PostgreSQL schema, a Firebird domain, an SQLite file;
- the **forms and right-click menus** offer what we have built for that database so far.

That is why the menus differ from one database to the next. It is not finished: some forms offer a change that is then refused, and some things a database can do have no screen yet.

**Always check the connection name before you run or save anything.** It is shown at the bottom of the editor.

## The databases

**Alpha 0.4 supports six databases.** They are the six we have worked on the longest and tested the most. They are not finished either. "Supported" means we are working on that database now. It is not a promise that it will work for you.

| Database | What is different about it |
| :--- | :--- |
| **[Firebird](Engine-Firebird)** | Has its own way of handling transactions, its own backup and repair services, and triggers for a whole database. |
| **[PostgreSQL](Engine-PostgreSQL)** | Has schemas, roles and privileges. Studio still opens an older tree and menus for it. |
| **[MySQL](Engine-MySQL)** | A "database" and a "schema" are the same thing. |
| **[MariaDB](Engine-MariaDB)** | Looks like MySQL but has grown apart from it, so Studio treats it separately. |
| **[DuckDB](Engine-DuckDB)** | A **file**, not a server. Files you attach belong to that session only. |
| **[SQLite](Engine-SQLite)** | A **file** is the database. Files you attach belong to that session only. |

[The six databases at a glance](https://scratchbird-software-inc.github.io/ScratchBird-Studio/status/data-engine-manager.html#engines) shows what works for each.

**The other 18 follow one at a time** (for example ClickHouse, CockroachDB, Redis, MongoDB or Neo4j). Some of them can be switched on now, but they are not supported, and most accept only one exact version of the database. We finish one before we start the next. We begin with open-source databases. Commercial ones are planned as add-ons during the beta, once the first 24 are solid. The beta begins only when every module is built and all 25 databases are fully supported: the 24 open-source ones and the ScratchBird Engine.

## Connecting

1. Open the **Data Navigator** and choose **Connectors**. If the kind of database you want is missing, press **Database Engines (On / Off)…** and switch it on.
2. Press **Register…** beside it.
3. Fill in the form. Server databases ask for a server, a port and a user; SQLite and DuckDB ask for a file.
4. Tick **Connect now** to connect straight away, and press **Register**.

![Registering an SQLite file](images/05-register-connection.png)

MariaDB and MySQL list a database only after you register it with the **Register existing … database** entry in the server's right-click menu.

## PostgreSQL: two trees

A PostgreSQL server opens the older tree first, with its own Query Tool, data grid, dashboard and forms. To see it in the same tree as the other databases, right-click the server and choose **Browse with the provider tree**. You can change back the same way. The newer tree does not do everything the older one does yet.

## Looking at data and changing it

Right-click a table and choose **Browse data** to see its rows.

![A table's rows](images/09-data-viewer.png)

You can edit a row when Studio can tell exactly which row you mean, normally through a primary key. Changes wait for you to save them.

In this build, take care with these:

- **Sorting and filtering act only on the rows already fetched**, even where the screen says the server did it. The normal limit is 1,000 rows.
- **An export holds only the fetched rows.**
- **Copy as SQL** can write statements that match the wrong rows when a table has no key. For MySQL and MariaDB the quoting is wrong too. Read the statements before you use them.
- **Redo** does nothing. To take back a deletion that is waiting, use the list of waiting changes.

## Backups and structure changes

Backup, restore and maintenance are in the right-click menus of servers, databases and files. What you can do, and whether you still need the database maker's own tool, differs for each one; see the page of your database in the table above. **Test a backup by restoring it somewhere else.**

Before you change a structure, read [Schema diagrams and changes](Schema-Review).

## Drawing a database

You can read a database's tables into a diagram: right-click the database, choose **Database workspace**, then **Design from this database…**. There is a reader for all six databases, but it has been tried through the screens mainly on PostgreSQL and SQLite.

![A diagram read from a database](images/31-erd-frappe-books.png)

## More

- [A tour of ScratchBird Studio](A-tour-of-ScratchBird-Studio)
- [Dashboards and monitoring](Dashboards-and-Monitoring)
- [The SQL editor, history and saved work](SQL-History-and-Saved-Work)
- [Troubleshooting](Troubleshooting)

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings; links and figures checked 1 January 2027. Not tried in a running program that day.*
