# Dashboards and monitoring

ScratchBird Studio (Studio for short) has two kinds of dashboard. Do not mix them up:

- **Database dashboards** (this page) show how a server or database is doing.
- **Analytics dashboards** show your own data, as charts. See [Analytics](Analytics).

## A database dashboard

Click a database in the Data Navigator and its dashboard opens. Depending on the database it shows the version, space used, cache use, transaction health, tables, and charts of how these change.

![A Firebird database dashboard](images/47-firebird-database-dashboard.png)

![A PostgreSQL server dashboard](images/46-postgresql-server-dashboard.png)

![A MariaDB database dashboard](images/48-mariadb-database-dashboard.png)

![A MySQL database dashboard](images/49-mysql-database-dashboard.png)

![A SQLite database dashboard](images/07-database-dashboard-sqlite.png)

What you see depends on the database, because each one reports different things. A file database like SQLite has no server to measure, for example. Where a value cannot be read, the dashboard is meant to say so instead of showing a zero.

**Dashboards are for looking.** They have no editing or administration buttons. The layout is changed in a separate dashboard editor, from the right-click menu (**Edit dashboard…**, or **Dashboard designer…** on MariaDB).

**PostgreSQL** opens an older dashboard, unless you have chosen **Browse with the provider tree** on that server.

## Collecting the numbers

An open dashboard takes its own readings. To keep taking them when no dashboard is open, you start a **collector**. Choose **Configure monitoring collection…** from the right-click menu of a server or database (**Monitoring policy…** on MariaDB, **Configure monitoring…** on PostgreSQL). You can set:

- which account it uses: that of the current connection, or a dedicated monitoring account;
- how often it takes a sample;
- how many samples it keeps;
- how long it may run before it stops (the *lease*).

Then press **Start collection**. **Stop collection** ends it.

A few things to know:

- The collector has **its own connection**. It does not use your SQL editor session.
- **Opening or closing a dashboard does not start or stop the collector.**
- **It stops when Studio stops.** Start it again after you restart Studio.
- For server databases, an administrator has to set up the monitoring keys first.
- An alert can only say "more than" a number, and collection must be stopped before you change one.

## What is kept, and for how long

Samples are normally kept **in memory**, so they are lost when Studio stops or the lease ends. The time ranges on a chart, such as 24 hours, show only what was sampled.

The code for a history that stays on disk is there for MySQL, MariaDB, SQLite and DuckDB. You choose it in the collection settings, and it is kept in a local file on the computer that runs Studio. The box for it is still labelled **Persist observations in ScratchBird**; that label is out of date, and the ScratchBird Engine is not needed. We have not tried this in the running program, so do not depend on it.

## Known problem: detailed statistics

On PostgreSQL, MySQL, MariaDB and DuckDB, asking for detailed statistics of a **whole server or database** can say "complete" when nothing was worked out. This is number 155 in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md).

## More

- [Working with different databases](Engine-Workflows)
- [Analytics](Analytics)
- [Troubleshooting](Troubleshooting)

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
