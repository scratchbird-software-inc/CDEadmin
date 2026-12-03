# Dashboards and monitoring

Robin shows how each server and database is doing, in two different places. Do not mix them up:

- **Database dashboards** (this page) show the health of a server or database.
- **Analytics dashboards** show your own data, as charts. See [Analytics](Analytics).

## A database dashboard

Click a database in the Data Navigator and its dashboard opens: engine version, space used, cache use, transaction health, tables, and charts of how these change.

![A Firebird database dashboard](images/47-firebird-database-dashboard.png)

![A PostgreSQL server dashboard](images/46-postgresql-server-dashboard.png)

![A MariaDB database dashboard](images/48-mariadb-database-dashboard.png)

![A MySQL database dashboard](images/49-mysql-database-dashboard.png)

![A SQLite database dashboard](images/07-database-dashboard-sqlite.png)

What you see depends on the database, because each one can only report what it really measures. A file database like SQLite has no server CPU to show, and Robin will not invent one. If something cannot be measured it says so; it never shows a zero that means "unknown".

**Dashboards are for looking.** They have no editing or administration buttons. A person with the right permission can change a dashboard's layout in a separate dashboard editor.

## Collecting the numbers

The charts come from a **collector**: Robin asks the database for its figures on a schedule and keeps them for a while. You set this up from the right-click menu of a server or database:

- which account the collector uses (the registered one or a dedicated monitoring account);
- how often it samples;
- how long it keeps the samples;
- an optional heartbeat that shows it is still running.

A few things to know:

- The collector has **its own connection**. It does not use, or commit anything in, your SQL editor session.
- **Opening or closing a dashboard does not start or stop collection.** Use the monitoring settings for that.
- Gaps and unavailable values stay visible on the charts.
- A server that is not connected shows its registration details and says so, rather than empty charts.

## What is kept, and for how long

In this alpha, the trend history is kept **in memory** while Robin runs, so it is lost when Robin stops. A permanent monitoring history (stored in ScratchBird) is planned but not part of Alpha 0.4. This is separate from your saved dashboards and your SQL history, which are kept.

## Known problems in this alpha

- Chart cards in Analytics do not yet fill their cards; the funnel chart is the smallest.

The full list is in [the findings file](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md).

## More

- [Working with different databases](Engine-Workflows)
- [Analytics](Analytics)
- [Troubleshooting](Troubleshooting)

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
