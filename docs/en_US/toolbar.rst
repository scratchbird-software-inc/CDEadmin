.. _toolbar:

****************
`Toolbar`:index:
****************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 3 of 5 labels and names this page puts in emphasis or literal text are present in the application's source. **2 were not found**: "Filtered Rows", "View Data". They may be renamed, ordinary emphasis, or features that have changed or gone, so treat this page as **unverified** until someone compares it with the interface.*

The pgAdmin toolbar provides shortcut buttons for frequently used features like
the Query Tool, View/Edit Data, Search Object and the PSQL Tool. This
toolbar is visible on the Object explorer panel. Buttons get enabled/disabled based on
the selected object node.

.. image:: /images/toolbar.png
    :alt: pgAdmin Toolbar
    :align: center

* Use the :ref:`Object filter <object-explorer-filter>` button to access
  the Object Filter popup. It helps you filter objects in the Object Explorer tree.
* Use the :ref:`Query Tool <query_tool>` button to open the Query Tool in the
  current database context.
* Use the :ref:`View Data <editgrid>` button to view/edit the data stored in a
  selected table.
* Use the :ref:`Filtered Rows <viewdata_filter>` button to access the Data Filter popup
  to apply a filter to a set of data for viewing/editing.

.. note:: Owner direction, 2026-11-06: the *View Data* and *Filtered Rows*
   buttons are replaced by one *Browse data* button. It opens the Query Tool
   holding ``SELECT`` of every column of the selected table or view, without
   running it. Its keyboard shortcut (Alt+Shift+V by default) is the former
   view data shortcut.
* Use the :ref:`Search objects <search_objects>` button to access the search objects
  dialog. It helps you search any database object.
* Use the :ref:`PSQL Tool <psql_tool>` button to open the PSQL in the current
  database context.



.. _object-explorer-filter:

*******************************
`Object Explorer Filter`:index:
*******************************
.. image:: /images/object_explorer_filter.png
  :alt: Object Explorer Filter Dialog
  :align: center

Use this tool to filter objects in the Object Explorer by
following fields:

* Use the *Tags* field to filter the servers with one or more server tags. The
  servers with any of the selected tags will be displayed in the Object Explorer.
  You can also create a new tag by typing in the field and pressing Enter.

Click the **Apply** button to apply the filter. Please note the object explorer will
refresh after applying the filter.