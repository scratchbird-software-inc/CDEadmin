# The SQL editor, history and saved work

![The SQL editor with a query and its result](images/10-sql-editor.png)

## Using the editor

1. Open the **SQL Editor** from the Applications menu, or right-click a database and choose its **Open … SQL editor…** entry.
2. Pick the connection the query is for.
3. Type your SQL and run it with **Ctrl+Enter** (or the play button).

Each editor session is tied to **one database connection**. Its colours, checks, plans, transaction buttons and result numbers all follow that database. **Before you run or save a script, read the connection name at the bottom.** Running a query for the wrong database is the easiest mistake to make.

If the connection is in *autocommit* mode, the Commit and Rollback buttons are switched off, because every statement is saved as it runs. If you start a transaction yourself, it behaves as that database normally does.

After you run a query the layout may show only the results. Use **SQL + Data** in the ribbon to see the query and its results together.

## History

When it is switched on, Robin remembers the SQL you ran, for you, for that connection and database, and in that language. You can search the history and bring a statement back into the editor.

- **Reloading text does not run it.** Look at the current connection and transaction first, then press Run.
- **Sensitive statements:** mark a statement as sensitive and its text is not kept.

## Saved work

Saved SQL files and saved designs are different things, each with its own owner and its own versions. A saved design is not a SQL file, and a SQL file is not a design.

## What is kept

SQL history, saved dashboards and test-data recipes are kept. Query results are not: what you see in the grid is a limited page of rows for looking at, not a backup, and it is not proof that a change you made actually reached the database.

## More

- [Working with different databases](Engine-Workflows)
- [Troubleshooting](Troubleshooting) (for example "No connection selected")
- [Developer notes on the SQL dialects](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/en_US/native_dialect_tooling.rst)

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
