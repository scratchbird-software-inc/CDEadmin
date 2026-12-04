.. _viewdata_filter:


******************************
`View/Edit Data Filter`:index:
******************************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 3 of 6 labels and names this page puts in emphasis or literal text are present in the application's source. **3 were not found**: "Data Filter dialog", "Filtered Rows", "View/Edit Data". They may be renamed, ordinary emphasis, or features that have changed or gone, so treat this page as **unverified** until someone compares it with the interface.*

You can access *Data Filter dialog* by clicking on *Filtered Rows* toolbar button
visible on the Browser panel or by selecting *View/Edit Data -> Filtered Rows*
context menu option.

.. note:: Owner direction, 2026-11-06: *Filtered Rows* is no longer offered
   from the toolbar or the context menu. *Browse data* replaced the
   *View/Edit Data* menu and opens the Query Tool holding the table's
   ``SELECT``; add a ``WHERE`` clause there to filter.

This allows you to specify an SQL Filter to limit the data displayed
in the edit grid window:

.. image:: images/viewdata_filter_dialog.png
    :alt: View Data filter dialog window
    :align: center
