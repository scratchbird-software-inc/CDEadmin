# Schema diagrams and changes

A **schema** is the structure of a database: its tables, columns and how they relate. In ScratchBird Studio (Studio for short) you can draw that structure, compare it, and change it. **Saving a diagram never changes a database.**

This part is unfinished. Diagrams and comparisons are useful today. **Do not run the SQL that a model or a comparison writes without reading it first.**

![Schema comparison](images/12-schema-comparison.png)

## Drawing a database

Right-click a database, choose **Database workspace**, then **Design from this database…**. Studio reads its tables, columns, keys and relationships into a new model. Give the model a clear title. You can also start from nothing, or import SQL or DBML.

![A model read from a database](images/31-erd-frappe-books.png)

A model has four levels, from a loose sketch of the things involved down to where the database runs. An import always makes a **new** model; it does not update one you have.

Things to know while you draw:

- **Every change to an element is saved at once** as a new version. **Undo** changes the picture and does not take back the saved change. To go back, use the version history.
- **Align** lays the diagram out again, so your own placing is lost.
- A note you add is kept but not shown.
- The **export** buttons do not write a file yet.

## Comparing

| What you want to compare | Where |
| :--- | :--- |
| Two databases, or a database and a saved copy of its structure | **Schema Comparison**. Checked on SQLite and DuckDB only. |
| A database and the SQL files in a project | **Data Developer**, under **Source control** |
| Two versions of a model | The version history of the model |
| A model and a database | The **Data dictionary** page. It compares tables, columns, types and whether a value is required. |

In Schema Comparison the options can be ticked but change nothing yet, and the two sides are shown by internal names. *A table missing from one side is not a request to delete it.*

## Changing a database

**One object at a time.** Right-click it and choose **Create…**, **Edit…** or **Drop…**. The form has a **SQL** tab that shows the statement before you apply it. **Drop** asks you to type the name. Adding, renaming and dropping a column works. On MariaDB, SQLite, DuckDB and Firebird the table form also lets you change an existing column or constraint, and then refuses to do it.

**From SQL files, in Data Developer.** Under **Source control** you can save a structure as files, change them, compare them with the database, see the plan and deploy it. A deploy stops if the database changed after the plan was made, and at the first step that fails. It shows a receipt at the end. It has been proven on SQLite only, it makes no plan for going back, and it does not copy the database first. **Make a backup yourself.**

**From a comparison.** **Schema Comparison** writes statements that create and drop. Where an object exists on both sides but differs, it leaves a comment for a person to complete.

**From a model.** This does not work well enough to use:

- A change plan compares the model with an earlier version that was accepted. If you choose the live database, it compares with nothing and creates every table again.
- The SQL leaves out primary keys and indexes, writes foreign keys only as comments, and has the wrong form for changed columns on MySQL, MariaDB and SQLite.
- The plan cannot be carried out from there, even after it is approved.

These are numbers 214 to 219 in [the list of findings](https://github.com/scratchbird-software-inc/ScratchBird-Studio/blob/master/docs/ALPHA400_FINDINGS.md).

## Diagrams are not backups

A diagram describes a structure. It does not contain your data. To recover a database, use its own backup and restore, and check the result.

## More

- [Working with different databases](Engine-Workflows)
- [A tour of ScratchBird Studio](A-tour-of-ScratchBird-Studio)

---
*Documentation last reviewed: 31 December 2026, against the source code and the list of findings. Not tried in a running program that day.*
