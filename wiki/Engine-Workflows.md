# Working with different databases

ScratchRobin can talk to many kinds of database, and each kind keeps its own rules. This page explains what that means when you use it.

![The database kinds Robin offers](images/32-connectors.png)

## The idea: Robin follows the database you pick

When you choose a database, Robin changes to match it:

- the **SQL editor** uses that database's own language, checks your SQL against it and offers its own commands;
- the **tree** on the left shows the kinds of things that database really has (a PostgreSQL schema, a Firebird trigger, an SQLite file) and nothing it does not have;
- the **forms and right-click menus** offer what that database and version support.

Robin does not squeeze every database into one lowest-common-denominator shape. That is why the menus differ from one database to the next.

**Always check the connection name before you run or save anything.** It is shown at the bottom of the editor.

## The databases

**Alpha 0.4 supports six databases.** They are the six we took all the way to the level of support we demand, which is why they are the ones we are releasing first. They are in the table below. This is still an alpha, so "supported" means a database has reached the level we are aiming for. It is not a promise that it will work for you.

| Database | What is different about it |
| :--- | :--- |
| **Firebird** | Uses its own transaction model, service operations (backup, repair) and triggers at the database level. |
| **PostgreSQL** | Has schemas, roles and privileges of its own, and forms that change with the PostgreSQL version. |
| **MySQL** | A "database" and a "schema" are the same thing. MySQL-specific administration applies. |
| **MariaDB** | Looks like MySQL but is handled separately, so check it separately. |
| **DuckDB** | A registered **file**, not a server. Files you attach during a session are part of that session only. |
| **SQLite** | A registered **file** is the database. Anything attached is part of the session only. |

**The other 18 follow one at a time** (for example ClickHouse, CockroachDB, Redis, MongoDB or Neo4j). We work on a single database until it passes the same tests and meets the same requirements as the first six, release its support, then start the next. Until a database has had its turn it is not part of the supported set. **We are starting with open-source databases** (all six above are), and we plan to add support for commercial databases during the beta period, one at a time and to the same standard. The [status table](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/en_US/implementation_status.rst) says what has been checked for each.

## Connecting

1. Open the **Data Navigator**, choose a database kind and press **Register…**.
2. Fill in the form. Server databases ask for a host, port and account; SQLite and DuckDB ask for a file.
3. Tick **Connect now?** to connect straight away.

![Registering an SQLite file](images/05-register-connection.png)

Some servers (MariaDB and MySQL) list their databases only after you register each one with **Register existing database…**.

## Looking at data and changing it

Right-click a table and choose **Browse data** to see its rows.

![A table's rows](images/09-data-viewer.png)

You can edit a row only when Robin can identify it for certain, normally through a primary key. A view, or a table with no key, can be browsed but not edited, because Robin will not guess which row you mean. Changes wait for you to save them.

## Backups and structure changes

Backup, restore and changes to a table's structure use reviewed steps that name the exact server and database or file. They are done with the database's own methods; read [Schema diagrams and reviewed changes](Schema-Review) before changing a structure.

## Drawing a database

You can read a registered database's tables into an entity-relationship diagram: right-click the database, choose **Database workspace**, then **Design from this database…**. The reader exists for all six supported databases, but so far it has been run through the interface only for PostgreSQL and SQLite. The ERD designer is getting surface fixes only for the moment; it will be tested against every supported database when we return to it, so expect rough edges.

![A diagram read from a database](images/31-erd-frappe-books.png)

## More

- [A tour of ScratchRobin](A-tour-of-ScratchRobin)
- [Dashboards and monitoring](Dashboards-and-Monitoring)
- [SQL history and saved work](SQL-History-and-Saved-Work)
- [Troubleshooting](Troubleshooting)

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
