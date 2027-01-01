.. _user_interface:

***********************
User interface
***********************

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). Checked by a program that day (``tools/doc_labels.py``): 5 of 5 labels and names this page puts in emphasis or literal text are present in the application's source. A label's presence in the source does not show that the screen is as described; the page was not compared with the running interface.*

ScratchBird Studio uses an engine-neutral application shell around provider-specific
content. The top-level menu contains project commands; engine, server, database
and object operations come from the context of the selected explorer node.

Main regions
============

The interface contains:

* the ScratchBird Studio application identity, command toolbar and project menus;
* a configurable controller rail for the Object Explorer, projects, diagrams,
  dashboards, scheduler and other tools (since 2026-11-05 a vertical activity
  bar on the left; its width and icon size, and the menu text size, are set in
  *View > Appearance and Accessibility…*);
* a branching Object Explorer with state, engine and object icons;
* dockable, resizable single-task workspaces; and
* status, notification and long-running-operation surfaces.

Commands
========

Menus and buttons are views over the command registry. Each command has a
stable identifier, label, icon, permission requirement, visibility rule and
enablement rule. This permits keyboard shortcuts, macros, security groups and
future menu layouts to invoke the same audited command.

Provider context
================

Selecting an engine, endpoint, database or object changes the available
commands. ScratchBird Studio asks that provider for its exact operations and does not add
another engine's commands. Firebird backup and validation, Redis TTL operations,
MongoDB aggregation pipelines and Neo4j graph plans therefore remain distinct
native experiences.

Forms and workspaces
====================

Each create, edit, inspect, maintenance or security task opens as one form.
Forms can be docked, moved, torn off into another window, or grouped as tabs by
the workspace manager. A provider form is not a large compound page containing
unrelated tabs from every engine.

Data Studio selects a specialized view for the provider model: relational
grid, document, graph, key-value, time-series, vector, search or analytical.
Query workspaces likewise use the provider's supported languages rather than
assuming SQL.

Properties
==========

*Properties* is an informational workspace. Depending on the exact object, it
may contain summary metadata, creation DDL or native definition, dependencies,
objects that depend on it, privileges, columns, constraints, indexes, triggers,
parameters and runtime state. Unsupported sections are absent, not empty
imitations of another engine.

Accessibility and personalization
=================================

The design system separates widget behavior from appearance. User preferences
can govern colors, contrast, fonts, text size, spacing, target size, tab size,
panel dimensions, handedness and interface language. Keyboard navigation,
visible focus, reduced motion and scalable layouts are required acceptance
conditions, not theme extras.

These settings, with named presets, are in *View > Appearance and
Accessibility…* (see :ref:`appearance_settings`); since 2026-11-05 they are
no longer listed in *File > Preferences*. (Later the same day: they are
Preferences pages again, under *Appearance and accessibility*, beside the
*Interface designer*; the View menu entry opens them. Preferences is the icon
at the foot of the activity bar. The Query Tool is not on the activity bar:
open it from a server, database or object in the Data Explorer, with *Tools >
Query Tool* or the node's context menu, and it starts with that connection
and the engine's own query tool.)

.. toctree::
   :maxdepth: 2

   menu_bar
   toolbar
   tabbed_browser
   tree_control
   preferences
   keyboard_shortcuts
   search_objects
