***********************************
ScratchBird Studio hard-fork status
***********************************

.. note::

   Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not
   yet released). Names and release status were checked on that date; the
   technical detail was not re-verified. See ``docs/DOCUMENTATION_STATUS.md``.


ScratchBird Studio (SBStudio), formerly ScratchRobin and before that CDEadmin, is an
independent hard fork of pgAdmin 4, based on pgAdmin 4 9.17.
It is not pgAdmin 4 and is not affiliated with or endorsed by the pgAdmin
Development Team.

Major divergences
=================

ScratchBird Studio extends the inherited Flask, React and Electron application into a
provider-driven administration environment. Its major divergences include:

* direct management of independent relational, document, graph, key-value,
  analytic, search, temporal and distributed database engines;
* capability-defined object catalogs, forms, actions and data editors;
* SQL and non-SQL query workspaces;
* semantic models, cubes and analytical structures;
* cross-model query workflows; and
* distributed-system control-plane operations with validation, approval,
  progress, cancellation, persistence, redaction and audit evidence.

Support for the ScratchBird engine is not included yet.

Product identity
================

The documentation and the program's screens use the name **ScratchBird Studio**. Its former
name, ScratchRobin, remains in some file names, settings and saved-file formats, so that
existing set-ups and saved work still open. A database product name appears only when identifying
that engine or its engine-specific feature surface.

The inherited Python package ``pgadmin``, JavaScript object ``pgAdmin``,
launcher ``pgAdmin4.py``, selected route and migration IDs, and some
``PGADMIN_`` variables remain as compatibility interfaces. They are not the
product name. They must be renamed only through an explicit compatibility and
migration plan. The same holds for names that begin with ``cdeadmin`` or
``scratchrobin``.

Attribution and licence
=======================

The upstream pgAdmin 4 code is Copyright (C) 2013-2026, The pgAdmin
Development Team and is distributed under the PostgreSQL Licence. ScratchBird Studio
retains that licence, upstream copyright headers, source history, and
applicable third-party notices.

ScratchBird Studio modifications are copyright their respective contributors.

The repository ``NOTICE`` and ``LICENSE`` files are authoritative for
redistribution. Upstream pgAdmin artwork, signing identities, package names,
update feeds and distribution endpoints are not ScratchBird Studio assets and must not
be used by a ScratchBird Studio release.

Release status
==============

The hard-fork product identity is established. Independent signing identities
and update endpoints are not yet assigned, so distribution remains blocked on
the product, legal, security and release-engineering gates recorded by the
ScratchBird Studio product-identity contract.

Repository independence
=======================

ScratchBird Studio has its own origin and does not track or merge from an upstream
remote. The retained Git history exists for provenance. If GitHub displays the
repository as part of the pgAdmin fork network, a repository administrator can
use GitHub's *Leave fork network* operation; see :doc:`project_governance`.
