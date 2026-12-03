# Analytics

**Analytics** turns the data in your databases into charts and dashboards. Everything you build lives in a **job**.

![The Analytics library](images/15-analytics-library.png)

## The idea in one minute

A **job** is a small project:

1. **Connections**: which databases it reads.
2. **Data sources**: the tables, views or queries it uses. Each is one of:
   - **Live**: asks the database every time. Always fresh, but limited to a small number of rows.
   - **Cached**: a copy kept in Robin's own local store and refreshed on a schedule or when you press a button. Fast, and it can be joined with other sources.
   - **Local**: a table that exists only in Robin, which you can edit.
3. **Displays**: one chart, table or number each: bar, line, area, pie, funnel, scatter, KPI, table and more.
4. **Dashboards**: several displays together, with filters that act on all of them.

![A job with its connections and data sources](images/16-analytics-job.png)

## A job has a status

| Status | Meaning |
| :--- | :--- |
| **WIP** | You are still working on it. |
| **DRAFT** | Ready for you to look over. |
| **PENDING** | Waiting for someone to approve it. |
| **APPROVED** | Approved and frozen. To change it you start a new revision. |

## Dashboards

Open a job and scroll to **Dashboards**; the selected dashboard appears below the lists, with its filters (here *region*, *channel* and *status*) and **Full screen** and **Presentation** buttons.

![A dashboard in full screen](images/17-analytics-dashboard.png)

> **Known problem in this build:** the charts are drawn small and are clipped inside their cards. See [the findings list](https://github.com/scratchbird-software-inc/CDEadmin/blob/master/docs/ALPHA400_FINDINGS.md).

## Sharing and delivery

You can give other people **view**, **edit** or **manage** access to a job. A person with *manage* access can also switch on:

- **Alerts** that tell you when a number crosses a line, and **subscriptions** that send a chart or table on a schedule;
- **Embeds**, which show one chart or dashboard inside another web page using short-lived signed links (there are no public links);
- a **dashboard server** that shows a dashboard on a screen on the wall, display only, with a token you can revoke;
- **AI drafting**, which asks an AI service you choose to suggest a chart. It sends only column names and your request (never your rows) and uses a key you type for that request, which is never stored.

Each of these is **off** until a person turns it on, and approving a job never turns any of them on. Your administrator also has to allow them on the server.

*These delivery features are new in Alpha 400 and are not pictured here yet.*

## Bringing in earlier work

If you used the earlier Questions & Dashboards or Library tools, **Convert earlier designs** copies them into a job. Press **Check** first: it shows exactly what would be copied and what could not be carried over, and changes nothing. Press **Convert** only when you are happy.
