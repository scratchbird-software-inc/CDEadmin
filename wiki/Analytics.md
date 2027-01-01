# Analytics

**Analytics** is the part of ScratchBird Studio (Studio for short) that turns the data in your databases into charts and dashboards. Everything you build lives in a **job**.

![The Analytics library](images/15-analytics-library.png)

It is unfinished. The limits that can give you a **wrong or incomplete number** are listed under [Know the limits](#know-the-limits-before-you-trust-a-number). Please read them before you use a figure.

## The idea in one minute

A **job** is a small project:

1. **Connections**: which databases it reads.
2. **Data sources**: the tables, views, procedures or queries it uses. Each is one of:
   - **Live**: asks the database for the data, but only for a small number of rows.
   - **Cached**: a copy kept in Studio's own local store, refreshed on a schedule or when you press a button. It can be joined with other stored sources.
   - **Local**: a table that exists only in Studio. You can define one, but there is no screen for putting rows in it yet.
3. **Displays**: one chart, table or number each.
4. **Dashboards**: several displays together, with filters that act on all of them.

![A job with its connections and data sources](images/16-analytics-job.png)

A connection must be open in the Data Navigator before a job can use it.

## A job has a status

| Status | Meaning |
| :--- | :--- |
| **WIP** | You are still working on it. |
| **DRAFT** | Ready for you to look over. |
| **PENDING** | Waiting for someone to approve it. |
| **APPROVED** | Approved and frozen. To change it you start a new revision. |

A new revision does not keep the job's collection, tags or sharing, so set those again. The comment you type when you change a status is kept only when you approve.

## Building displays

Choose a data source, how to show it (bar, line, area, pie, funnel, scatter, KPI, table and more), and set its options.

![The display editor](images/41-analytics-display-editor.png)

There are 23 kinds of display. Maps and network graphs are among those still missing.

**Data sources** can be a table, view or procedure, a query, or a join of two stored sources. A procedure that needs values to start cannot be used yet, and neither can a query with parameters.

![A new data source](images/42-analytics-new-datasource.png)

![The join builder](images/43-analytics-join-builder.png)

## Dashboards

Open a job and scroll to **Dashboards**. The selected dashboard appears below the lists, with its filters (here *region*, *channel* and *status*) and the **Full screen** and **Presentation** buttons.

![A dashboard in full screen](images/17-analytics-dashboard.png)

## Know the limits before you trust a number

These are known faults in this build. The screen does not warn you about them.

- **Totals and filters may cover only part of the data.** They count the first 200 rows of a live source, and the first 2,000 of a cached one.
- **A chart draws at most 24 rows**, and does not say that it left some out.
- **Show as a data table** and the exports give the rows behind a chart, not the totals that the chart shows.
- **Automatic refresh** may show a result that is up to five minutes old.
- **Some charts are drawn smaller than their cards.** The funnel is the smallest.
- **Retry** in the Monitor says it has started even when it failed.

Each one is in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md) (numbers 192 to 204).

## Sharing and delivery

These are in the **Share & Deliver** menu:

![The Share & Deliver menu](images/21-share-and-deliver-menu.png)

**Share** sets who may view, edit or manage the job.

![Share a job](images/23-analytics-share.png)

**Alerts** tell you when a number crosses a line, and **subscriptions** send a chart or table on a schedule. They start switched off, and **Switch on** is a separate step.

![Alerts and subscriptions](images/22-analytics-alerts.png)

**Embeds** show one chart or dashboard inside another web page. The **dashboard server** shows a dashboard on another screen, for display only.

![Embeds](images/24-analytics-embeds.png)
![Dashboard server](images/25-analytics-dashboard-server.png)

**Notifications** lists the messages from your alerts and subscriptions.

![Notifications](images/45-analytics-notifications.png)

Alerts, subscriptions, embeds and the dashboard server are **off** until an administrator allows them and a person turns them on. Approving a job does not turn any of them on.

## Drafting with AI

**Draft with AI**, in the **Edit** menu, asks an AI service you choose to suggest a chart. It is built to send the names and types of your columns and your request, and not your rows. You type your own key for each request. It is greyed out until an administrator allows it, as in this picture. We have not tried it with a live AI service yet.

![The Edit menu, with Draft with AI switched off](images/44-analytics-edit-menu.png)

## Bringing in earlier work

If you used the earlier Questions & Dashboards or Library tools, **Convert earlier designs** copies them into a job. Press **Check** first: it shows what would be copied and what could not be carried over, and changes nothing. Then press **Convert** if you are happy with it.

![Convert earlier BI designs](images/26-analytics-convert.png)

**Import dashboards** and **Export dashboards** exchange dashboards with Metabase and Apache Superset. Open a job that has a connection first: the **Import a dashboard** button on the start page cannot be completed without one.

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
