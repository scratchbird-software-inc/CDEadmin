# Schema diagrams and reviewed changes

A **schema** is the structure of a database: its tables, columns and how they relate. Robin lets you draw that structure, compare versions of it, and plan changes to a real database. **A diagram never changes a database by itself.** Every change is a plan you review first.

![Schema comparison](images/12-schema-comparison.png)

## What you can do

- **Draw** a database as an entity-relationship diagram, built from the live database or sketched from scratch.
- **Compare** two things: a live database, a saved design, an earlier version of a design, or a script.
- **Plan** the changes needed to make one match the other, and review each statement before anything runs.

## Reading a database into a diagram

Right-click a database, choose **Database workspace**, then **Design from this database…**. Robin reads its tables, columns, keys and relationships and opens them as a draft model. Giving the model a clear title helps later.

![A model read from a database](images/31-erd-frappe-books.png)

The diagram shows the model at several levels, from a loose sketch of the things involved down to the physical tables. A **Loss Report** lists anything that could not be carried across, so you know what the picture leaves out.

## Changing a database safely

1. **Capture** the exact database you mean. Check what was captured and what was left out. *A table missing from a view is not a request to delete it.*
2. **Save** your design before you edit it. Robin keeps every saved version.
3. **Compare** the saved version, your edited design and the database as it is now.
4. **Review** each statement the plan would run, what depends on it, whether any data would be kept, and which things would be deleted. Anything Robin cannot do safely is marked blocked; for those you write the SQL yourself in the SQL editor. A preview never means a change was made.
5. **Apply** only a plan the database's connector can carry out, with the connection that owns it and the review you approved.
6. **Check afterwards.** Robin reads the database again and shows a receipt.

## When Robin says no

Some changes are refused because Robin cannot be sure to keep your data, indexes, triggers or foreign keys. SQLite and DuckDB can rebuild a table, but only within clear limits. Robin tells you what it cannot do rather than guessing.

## Diagrams are not backups

A diagram describes a structure; it does not contain your data. To recover a database, use that database's own backup and restore, and check the result.

## More

- [Working with different databases](Engine-Workflows)
- [A tour of ScratchRobin](A-tour-of-ScratchRobin)

---
*Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not yet released).*
