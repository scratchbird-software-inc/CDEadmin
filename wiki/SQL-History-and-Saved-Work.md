# The SQL editor, history and saved work

This page is about the SQL editor in ScratchBird Studio (Studio for short).

![The SQL editor with a query and its result](images/10-sql-editor.png)

## Using the editor

1. Open your database in the Data Navigator, so that it is connected.
2. Open the **SQL Editor** from the Applications menu.
3. Pick the database in the **Connection** list.
4. Type your SQL and press **Ctrl+Enter** or **F9** to run the statement. **F5** runs the whole script.

Each editor is tied to **one connection**. **Before you run or save a script, read the connection name at the bottom.** Running a query on the wrong database is an easy mistake to make.

With **Auto-Commit** on, every statement is saved as it runs, and Commit and Rollback are switched off.

After you run a query the layout may show only the results. This is intended. Press **SQL + Data** in the ribbon to see the query and its results together.

PostgreSQL's older tree opens an older **Query Tool** instead. This page does not describe that one.

## What helps you while you type

- **Completion** offers the language's keywords. On Firebird and DuckDB it also offers the names of objects already loaded.
- The **visual builder** draws a query and writes the SQL. There is [a guide to it](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/how-to/visual-builder-cte-and-window-queries.md).

## Take care with these

- **The plan window for SQLite and DuckDB runs your statement** instead of explaining it. If the statement changes data, the data is changed. Do not use it on a statement you are not ready to run.
- **A query longer than one minute is reported as failed.** The database may still be working on it, and Studio can no longer show the result or cancel it.
- **A failed save can go unreported.** With Auto-Commit on, if the commit after a statement fails, the screen still shows success. PostgreSQL is not affected. Read the data back when it matters.
- **Explain Plan** works for PostgreSQL and Firebird only. On the other four the button is there and is always refused.

These are numbers 171 to 174 in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md).

## History

**History is off until you turn it on.** Open it with **View › Query History Drawer**, and tick **Keep the SQL I run in history**. There you also choose how many days and how many entries to keep.

It then keeps the SQL you run on that database, whether it worked, how long it took and how many rows it gave. You can search it and bring a statement back into the editor.

- **Bringing a statement back does not run it.** Look at the current connection first, then run it.
- If a statement holds something private, choose **Suppress Sensitive SQL from Persistent History** in the **Query** menu before you run it.

## Saved work

- **Save** downloads a new file each time. It does not write over the file you opened.
- **Snippets** and **Quick Queries** keep pieces of SQL that you use often inside Studio.
- A **SQL notebook** holds notes and SQL together in a project. You can write one and save it, but you cannot run its SQL yet.
- A saved **design** (a diagram) is a different thing from a SQL file, and has its own versions.

## What is not kept

Query results are not kept. The grid shows a limited number of rows, and an export holds only those rows. It is not a backup.

## More

- [Working with different databases](Engine-Workflows)
- [Troubleshooting](Troubleshooting)
- [Developer notes on the SQL dialects](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/en_US/native_dialect_tooling.rst)

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
