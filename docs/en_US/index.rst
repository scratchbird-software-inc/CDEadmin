***********************
ScratchRobin CDE Admin
***********************

.. note::

   Documentation last reviewed: 3 December 2026, for Alpha 0.4 (in preparation, not
   yet released). Names and release status were checked on that date; the
   technical detail was not re-verified. See ``docs/DOCUMENTATION_STATUS.md``.


Welcome to ScratchRobin CDE Admin (CDEadmin), an independent hard fork of pgAdmin 4 9.17.
CDEadmin is a provider-driven, multi-engine and multi-model administration environment for
ScratchBird and independently managed database platforms. PostgreSQL remains
a supported engine, but it is not the global product identity.

Owner direction, 2026-11-07: the product is named **ScratchRobin**, short name
**Robin** (as ScratchBird's short name is Bird). A *CDE admin* is the class of
product ScratchRobin belongs to. CDE stands for convergent data engine, a new
approach to databases that works like a data hypervisor. A CDE admin
administers many different types of engines and provides unified cross-engine
tools, producing results that a single engine could not, or that would
otherwise need several specialised tools. CDEadmin remains the repository name
and the name of the application's directories and code namespaces. The naming
in the paragraph above predates this direction.

The inherited PostgreSQL administration chapters remain useful for the
PostgreSQL provider. Other providers expose their own objects, forms, query
languages and workspaces according to capability. See :doc:`cdeadmin_hard_fork`
for the fork relationship, major divergences, compatibility names and full
upstream attribution.

.. toctree::
   :maxdepth: 2

   getting_started
   cdeadmin_hard_fork
   project_governance
   cdeadmin_architecture
   six_engine_completion
   six_engine_remaining_work
   project_shell_behaviour
   ui_unified_design
   ui_standard
   data_navigator_surfaces
   sql_editor_notifications
   data_navigator_outstanding_work
   ui_unification_status
   ui_server_editor_retirement
   robin_master_plan
   firebird_driver_development
   mysql_driver_development
   mariadb_driver_development
   postgresql_driver_development
   postgresql_functional_completion
   sqlite_driver_development
   duckdb_driver_development
   cockroachdb_driver_development
   yugabytedb_ysql_driver_development
   yugabytedb_ycql_driver_development
   tidb_driver_development
   vitess_driver_development
   dolt_driver_development
   mysql_wire_parity
   postgresql_wire_parity
   xtdb_driver_development
   immudb_driver_development
   ignite_driver_development
   cassandra_driver_development
   foundationdb_driver_development
   tikv_driver_development
   redis_driver_development
   mongodb_driver_development
   clickhouse_driver_development
   influxdb_driver_development
   neo4j_driver_development
   milvus_driver_development
   opensearch_driver_development
   opensearch_sql_ppl_driver_development
   appearance_settings
   interface_designer
   implementation_status
   implementation_status_history
   python_runtime_policy
   native_packaging_and_driver_packs
   report_delivery
   external_database
   connecting
   managing_cluster_objects
   managing_database_objects
   modifying_tables
   management_basics
   backup_and_restore
   developer_tools
   processes
   pgagent
   contributions
   release_notes
   licence

.. note:: Postgres, PostgreSQL and the Slonik Logo are trademarks or
    registered trademarks of the `PostgreSQL Community Association of Canada
    <https://www.postgres.ca/>`_, and used with their permission.

.. toctree::
   :hidden:

   compact_forms
   native_navigation_forms
   firebird_functional_completion
   firebird_editor_diagnostics
   firebird_data_workflows
   firebird_desktop_lifecycle
   firebird_platform_release
   firebird_form_parity
   firebird_dashboards
   firebird_dashboard_collectors
   firebird_catalog_completeness
   monitoring_history
   ddn_database_roundtrip
   ddn_adopted_runtime
   ddn_physical_schema_vocabulary
   mysql_functional_completion
   mysql_implementation_priorities
   mysql_router_hosts
   mariadb_functional_completion
   duckdb_functional_completion
   sqlite_functional_completion
   native_dialect_tooling
   analytics_data_structures
   analytics_saved_questions
   analytics_dashboards
   analytics_permissions
   analytics_alerts
   analytics_embedding
   analytics_query_builder_ui
   analytics_dashboard_ui
   analytics_models_view
   analytics_ui_mysql_handoff
   analytics_ui_design_definition
   analytics_ui_donor_review
   analytics_ui_decision_sheet
   analytics_ui_specification
   sql_builder
