.. _diagrams_tool:

*********************
`Diagrams`:index:
*********************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 15 of 17 labels and names this page puts in emphasis or literal text are present in the application's source; not found: "Crow's foot ERD", "metadata and SBN diagrams". A label's presence in the source does not show that the screen is as described; the page was not compared with the running interface.*

.. note::

   Owner direction, 2026-11-06: ScratchBird Studio makes named diagrams with the
   Diagrams tool. Diagrams are SBN (Diagram Design Notation) documents; SBN
   renders and edits them. The default notation is crow's foot
   (``erd.crowfoot@1``). Added 2026-11-08.

The Diagrams tool keeps named diagrams as project assets. Open it from
*Tools > Diagrams* or from the *Diagrams* icon on the activity bar. *Tools >
New Diagram…* opens the same panel with the *New diagram* dialog.

Creating a diagram
==================

The *New diagram* dialog (form reference SR-F-010016) asks for:

* **Diagram name**: shown in the Diagrams panel, the Project Explorer and the
  diagram's title. It cannot contain line breaks.
* **Project**: a project you can edit, or *New project…*, which creates one
  (ID ``diagrams`` and name *Diagrams* unless you change them).
* **Notation**: the notation of the diagram's first view.

  * *Crow's foot ERD* (default): tables and views with their fields;
    relations carry crow's-foot cardinality marks.
  * *SBN relations graph*: the notation of ScratchBird Studio's catalog
    diagrams.
  * *Chen ERD*, *UML class diagram*, *Object-role model* and *Chebotko
    logical diagram* are listed but unavailable: ScratchBird Studio cannot yet
    map catalog objects into them.

A new diagram starts empty. Before it is stored, SBN verifies it. It then
opens in the SBN designer, where you can add elements and views, and save
new revisions.

The diagrams panel
==================

The Diagrams panel (form reference SR-F-010015) lists the diagrams in every
project you can open, grouped by project, with each diagram's notation.
Double-click a diagram to open it: in the SBN designer if you can edit the
project, otherwise in the read-only SBN viewer. Dashboard drafts and other
SBN assets are not diagrams and are not listed; they remain in the Project
Explorer.

A diagram is a project asset of type ``ddn-workspace`` whose metadata
records ``{"diagram": {"schema": "cdeadmin.diagram.v1", "notation": ...}}``.

Adding database objects: To Diagram
===================================

.. note::

   Added 2026-11-08 for Firebird, MySQL, MariaDB, SQLite and DuckDB
   databases in the Data Explorer. PostgreSQL's database and table nodes come
   from the inherited pgAdmin tree and do not offer it yet, and a server node
   alone (one element for the server and each instance, without a database)
   is not offered yet.

Right-click a registered database, or a table or view in it, and choose *To
Diagram*. The submenu lists the diagrams you can edit; *New diagram…* opens
the Diagrams panel to create one. The first opening of the submenu may show
*Loading diagrams…* while the list is read.

Choosing a diagram:

* reads the database's catalog the way *metadata and SBN diagrams* does, with
  each table and view, its columns and one relation per foreign key;
* puts those declarations in a file of the diagram,
  ``objects/<engine>-<id>.sbnd``, one per connection and database;
* adds the database (all its tables and views) or the chosen table or view
  to the diagram's view. Foreign keys between objects in the view are drawn
  with crow's-foot cardinality. The referencing side is zero or many; the
  referenced side is one when every foreign-key column is NOT NULL, and zero
  or one otherwise;
* groups them in nested regions: the host, the connection (with its port),
  the database, then the database's own containers (schemas, attached
  databases, DuckDB catalogs);
* has SBN verify the result, saves it as a new version of the diagram, and
  opens it.

Adding a database again refreshes its file from the current catalog. Objects
that are no longer in the database leave the view, and edits made to that
file in the designer are replaced. The diagram's view keeps its title,
layout and appearance.
