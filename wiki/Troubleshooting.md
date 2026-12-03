# Troubleshooting

## I cannot sign in

- The sign-in asks for three things: your **user name**, your **password** and the **database key** that unlocks your saved connections. The demo prints all three when it starts.
- If you see *You must sign in to view this resource*, the page timed out: sign in again.

## The SQL editor says "No connection selected"

Click the **Connection** list and choose your database. The list only shows connections that are open; open the database in the Data Navigator first. (We know this is not obvious; it is on the [findings list](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md).)

## My query failed and all it says is "OperationalError"

That is the database's error without its explanation. The usual cause is a misspelt table or column name. Check the names in the Data Navigator and try again. We are working on showing the full message.

## I opened an application and got a second copy

Opening an application again currently makes a new tab (for example *Data Navigator #2*). Close the extra tab; this is a known problem.

## A screen looks cut off

Robin is designed for a normal laptop or desktop screen. If part of a panel is hidden, close the left drawer (the button at the top of the left bar) or widen the window.

## Charts in a dashboard are small or cut off

Known problem in this build. Use **Show as a data table** under a card to see its numbers, or **Export SVG** to save the chart.

## A connection will not open

- Check the host, port, user name and password in the connection's form.
- Make sure the database is running and your computer can reach it.
- For SQLite and DuckDB, the *file* must exist and be readable.
- Some databases need extra programs (drivers) installed first; the developer setup guide lists them.

## Where do I report a problem?

Open an issue on the [project page](https://github.com/scratchbird-software-inc/CDEadmin/issues), and see [the findings list](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md) for what we already know. Please **do not paste passwords or keys** into an issue. For security problems, read [SECURITY.md](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/SECURITY.md) and report privately.

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
