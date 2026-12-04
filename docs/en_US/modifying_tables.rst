.. _modifying_tables:

**************************************
`Creating or Modifying a Table`:index:
**************************************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 3 of 3 labels and names this page puts in emphasis or literal text are present in the application's source. A label's presence in the source does not show that the screen is as described; the page was not compared with the running interface.*

pgAdmin 4 provides dialogs that allow you to modify all table properties and
attributes.

To access a dialog that allows you to create a database object, right-click on
the object type in the pgAdmin tree control, and select the *Create* option for
that object.  For example, to create a new table, Select a database from the tree control, select the schema under the database, right-click on the *Tables*
node, and select *Create Table...*

.. toctree::
   :maxdepth: 1

   check_dialog
   column_dialog
   exclusion_constraint_dialog
   foreign_key_dialog
   index_dialog
   primary_key_dialog
   rls_policy_dialog
   rule_dialog
   table_dialog
   trigger_dialog
   unique_constraint_dialog
