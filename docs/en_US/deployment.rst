.. _deployment:

*******************
Deployment
*******************

.. note::

   Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not
   yet released). Names and release status were checked on that date; the
   technical detail was not re-verified. See ``docs/DOCUMENTATION_STATUS.md``.


ScratchBird Studio supports source/development execution, a packaged desktop runtime,
production WSGI/web-server hosting and containers. Independent ScratchBird Studio
packages, signing keys and update feeds are required; pgAdmin package IDs,
repositories, keys and update services must not be reused.

The desktop runtime bundles the Python application and an embedded browser
engine. Packaged users therefore do not need a separate Python or browser
installation. Server deployments may use ScratchBird Studio's own application server for
development or place the WSGI application behind Apache or another supported
production server.

Current builds are development builds and are not release-approved. See
:doc:`implementation_status` and :doc:`project_governance`.

.. toctree::
   :maxdepth: 2

   config_py
   desktop_deployment
   server_deployment
   container_deployment
