# Troubleshooting

Common problems in ScratchBird Studio (Studio for short), and what to do. Many of them are faults we know about. They are in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md).

## I cannot sign in

- The sign-in asks for three things: your **User name**, your **User password** and the **Database key** that unlocks your saved connections. You chose them the first time you started Studio. The demo prints its own when it starts.
- Resetting a forgotten password by e-mail is not finished.
- If you see *You must sign in to view this resource*, the page timed out. Sign in again.

## The kind of database I want is not listed

At a first start most kinds are switched off. On the **Connectors** page, press **Database Engines (On / Off)…** and switch on the ones you use.

## My MySQL or MariaDB server shows no databases

Studio does not list them by itself yet. Right-click the server and choose the **Register existing … database** entry for each one.

## The SQL editor says no connection is selected, or no database is connected

The **Connection** list shows only connections that are open. Go to the Data Navigator, open the server, and then open the row of the database itself. Then choose it in the list.

## A connection will not open

- Check the server, port, user name and password in the connection's form.
- Make sure the database is running and your computer can reach it.
- For SQLite and DuckDB, the *file* must exist and be readable.
- MySQL, MariaDB and DuckDB need extra client libraries. The developer tools install them; the [developer setup guide](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/DEVELOPER_SETUP.md) lists them.

## A file database asks for a password it does not have

This can still happen with SQLite or DuckDB when you open the database after a restart. It is a known fault. Leave the password empty and continue.

## My query failed and the message does not say why

SQLite shows its own message. Other databases may show only a kind of error, such as "OperationalError". The usual cause is a misspelt table or column name. Check the names in the Data Navigator and try again.

## My query was reported as failed after a minute

Studio stops waiting after one minute, while the database may still be working. Before you run it again, check whether it is still running or has already changed something.

## I ran a query and my SQL disappeared

The editor switched to showing only the result. Press **SQL + Data** in the ribbon to see both.

## Sorting or filtering does not find a row I know is there

The data viewer sorts and filters only the rows it has already fetched, normally the first 1,000. Raise the row limit, or write a query with a WHERE clause in the SQL editor.

## A total in Analytics looks too small

Totals and filters may cover only the first rows of the data. See [the limits in Analytics](Analytics#know-the-limits-before-you-trust-a-number).

## PostgreSQL looks different from the pictures

PostgreSQL still opens an older tree and older menus. Right-click the server and choose **Browse with the provider tree** to see the newer ones.

## I opened an application and got a second copy

Opening an application again makes a new tab, for example *Data Navigator #2*. Close the extra tab.

## The tree closed itself when I came back to it

The Data Navigator folds its tree when you return to it from another tab. Open it again; nothing is lost.

## A chart is small inside its card

Some charts, and the funnel most of all, are drawn smaller than their cards. **Show as a data table** shows the rows behind the chart.

## A screen looks cut off

Studio is designed for a normal laptop or desktop screen. If part of a panel is hidden, close the left drawer (the button at the top of the left bar) or widen the window.

## Where do I report a problem?

Look in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md) first, then open an issue on the [project page](https://github.com/scratchbird-software-inc/ScratchBird-Studio/issues). **Do not paste passwords or keys** into an issue.

**For a security problem, do not put the details in a public issue.** Read [SECURITY.md](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/SECURITY.md) first.

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
