.. _managing_database_objects:

**********************************
`Managing Database Objects`:index:
**********************************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 2 of 3 labels and names this page puts in emphasis or literal text are present in the application's source. **1 were not found**: "Create Cast". They may be renamed, ordinary emphasis, or features that have changed or gone, so treat this page as **unverified** until someone compares it with the interface.*

pgAdmin 4 provides simple but powerful dialogs that you can use to design and
create database objects.  Each dialog contains a series of tabs that you use to
describe the object that will be created by the dialog; the SQL tab displays the
SQL command that the server will execute when creating the object.

To access a dialog that allows you to create a database object, right-click on
the object type in the pgAdmin tree control, and select the *Create* option for
that object.  For example, to create a new cast, right-click on the *Casts*
node, and select *Create Cast...*

.. toctree::
   :maxdepth: 1

   cast_dialog
   collation_dialog
   domain_dialog
   domain_constraint_dialog
   event_trigger_dialog
   extension_dialog
   foreign_data_wrapper_dialog
   foreign_server_dialog
   foreign_table_dialog
   fts_configuration_dialog
   fts_dictionary_dialog
   fts_parser_dialog
   fts_template_dialog
   function_dialog
   language_dialog
   materialized_view_dialog
   procedure_dialog
   publication_dialog
   schema_dialog
   sequence_dialog
   subscription_dialog
   trigger_function_dialog
   type_dialog
   user_mapping_dialog
   view_dialog
