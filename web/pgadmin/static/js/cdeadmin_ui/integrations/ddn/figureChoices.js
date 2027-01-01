/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the lists on the monitoring screens offer. The host chooses, sorts, counts and draws
// (web/pgadmin/cdeadmin/workspace/figures.py); figureChoices.spec.js and test_figures.py keep the two in step.

export const FIREBIRD_ACTIVITY = Object.freeze([
  {id: 'findings', label: 'Policy attention findings'},
  {id: 'attachment_details', label: 'Attachments'},
  {id: 'transaction_details', label: 'Transactions'},
  {id: 'statement_details', label: 'Statements'},
  {id: 'compiled_details', label: 'Compiled statement identities'},
  {id: 'compiled_counts', label: 'Visible compiled statement count'},
  {id: 'wire_counts', label: 'Visible wire encryption coverage'},
  {id: 'protection_details', label: 'Backup, encryption and replica state'},
  {id: 'role_details', label: 'Visible roles'},
  {id: 'crypt_identity', label: 'Native encryption plugin and key names'},
  {id: 'creator_details', label: 'Visible database creators'},
  {id: 'global_mapping_details', label: 'Visible global authentication mappings'},
  {id: 'grant_details', label: 'Visible grants'},
  {id: 'mapping_details', label: 'Local authentication mappings'},
  {id: 'client_details', label: 'Client transport'},
  {id: 'file_details', label: 'Secondary files and shadows'},
  {id: 'page_inventory', label: 'Native allocated page inventory'},
  {id: 'backup_details', label: 'Native physical backup history'},
  {id: 'publication_details', label: 'Publications'},
  {id: 'publication_table_details', label: 'Publication tables'},
  {id: 'security_counts', label: 'Visible security inventory'},
  {id: 'user_counts', label: 'Visible user plugin counts'},
  {id: 'schema_counts', label: 'Table and view counts'},
  {id: 'schema_health', label: 'Schema health observations'},
  {id: 'configuration_details', label: 'Effective operational configuration'},
  {id: 'table_details', label: 'Table record activity (name order)'},
]);

export const RANK_FIELDS = Object.freeze({
  table_details: [
    'record_seq_reads_per_second', 'record_idx_reads_per_second', 'record_inserts_per_second', 'record_updates_per_second',
    'record_deletes_per_second', 'record_waits_per_second', 'record_conflicts_per_second', 'backversion_reads_per_second',
  ],
  schema_counts: [
    'count',
  ],
  user_counts: [
    'count',
  ],
  wire_counts: [
    'count',
  ],
  endpoint_databases: [
    'allocated_bytes', 'memory_used', 'user_attachments', 'page_reads_per_second', 'page_writes_per_second', 'oldest_age_seconds',
  ],
  version_distribution: [
    'count',
  ],
});

export const FIREBIRD_TREND_METRICS = Object.freeze([
  {id: 'io.page_reads', label: 'Page reads / second', scope: 'database'},
  {id: 'io.page_writes', label: 'Page writes / second', scope: 'database'},
  {id: 'records.record_inserts', label: 'Record inserts / second (not commits)', scope: 'database'},
  {id: 'records.record_updates', label: 'Record updates / second (not commits)', scope: 'database'},
  {id: 'records.record_deletes', label: 'Record deletes / second (not commits)', scope: 'database'},
  {id: 'attachments.user', label: 'Visible user attachments', scope: 'database'},
  {id: 'transactions.visible_total', label: 'Visible transactions', scope: 'database'},
  {id: 'memory.memory_used', label: 'Database memory used (bytes)', scope: 'database'},
  {id: 'io.page_fetches', label: 'page fetches / second', scope: 'database'},
  {id: 'io.page_marks', label: 'page marks / second', scope: 'database'},
  {id: 'records.record_seq_reads', label: 'record seq reads / second', scope: 'database'},
  {id: 'records.record_idx_reads', label: 'record idx reads / second', scope: 'database'},
  {id: 'records.record_backouts', label: 'record backouts / second', scope: 'database'},
  {id: 'records.record_purges', label: 'record purges / second', scope: 'database'},
  {id: 'records.record_expunges', label: 'record expunges / second', scope: 'database'},
  {id: 'records.record_locks', label: 'record locks / second', scope: 'database'},
  {id: 'records.record_waits', label: 'record waits / second', scope: 'database'},
  {id: 'records.record_conflicts', label: 'record conflicts / second', scope: 'database'},
  {id: 'records.backversion_reads', label: 'backversion reads / second', scope: 'database'},
  {id: 'records.fragment_reads', label: 'fragment reads / second', scope: 'database'},
  {id: 'records.record_rpt_reads', label: 'record rpt reads / second', scope: 'database'},
  {id: 'records.record_imgc', label: 'record imgc / second', scope: 'database'},
  {id: 'memory.memory_allocated', label: 'memory allocated (bytes)', scope: 'database'},
  {id: 'memory.max_memory_used', label: 'max memory used (bytes)', scope: 'database'},
  {id: 'memory.max_memory_allocated', label: 'max memory allocated (bytes)', scope: 'database'},
  {id: 'attachments.active_user', label: 'Visible active user attachments', scope: 'database'},
  {id: 'attachments.idle_user', label: 'Visible idle user attachments', scope: 'database'},
  {id: 'transactions.active', label: 'Visible transactions: active', scope: 'database'},
  {id: 'transactions.read_only', label: 'Visible transactions: read only', scope: 'database'},
  {id: 'transactions.oldest_age_seconds', label: 'Visible transactions: oldest age seconds', scope: 'database'},
  {id: 'derived.allocated_bytes', label: 'Allocated database space (bytes)', scope: 'database'},
  {id: 'derived.configured_cache_bytes', label: 'Configured page cache (bytes)', scope: 'database'},
  {id: 'derived.next_minus_oit', label: 'Next minus OIT (transaction numbers)', scope: 'database'},
  {id: 'derived.next_minus_oat', label: 'Next minus OAT (transaction numbers)', scope: 'database'},
  {id: 'derived.next_minus_ost', label: 'Next minus OST (transaction numbers)', scope: 'database'},
  {id: 'connection_count', label: 'Service-visible attachments', scope: 'server'},
]);

export const MYSQL_TREND_METRICS = Object.freeze([
  {id: 'Threads_connected', label: 'Server connections (includes collectors)'},
  {id: 'Threads_running', label: 'Server running threads'},
  {id: 'Questions', label: 'Questions / second (server-wide)'},
  {id: 'Com_select', label: 'Com_select / second (server-wide)'},
  {id: 'Com_insert', label: 'Com_insert / second (server-wide)'},
  {id: 'Com_update', label: 'Com_update / second (server-wide)'},
  {id: 'Com_delete', label: 'Com_delete / second (server-wide)'},
  {id: 'Com_commit', label: 'Com_commit / second (server-wide)'},
  {id: 'Com_rollback', label: 'Com_rollback / second (server-wide)'},
  {id: 'Bytes_received', label: 'Bytes_received / second (server-wide)'},
  {id: 'Bytes_sent', label: 'Bytes_sent / second (server-wide)'},
  {id: 'Slow_queries', label: 'Slow_queries / second (server-wide)'},
  {id: 'Innodb_row_lock_waits', label: 'Innodb_row_lock_waits / second (server-wide)'},
  {id: 'Innodb_rows_read', label: 'Innodb_rows_read / second (server-wide)'},
  {id: 'Innodb_rows_inserted', label: 'Innodb_rows_inserted / second (server-wide)'},
  {id: 'Innodb_rows_updated', label: 'Innodb_rows_updated / second (server-wide)'},
  {id: 'Innodb_rows_deleted', label: 'Innodb_rows_deleted / second (server-wide)'},
]);

export const POSTGRESQL_TREND_METRICS = Object.freeze([
  {id: 'numbackends', label: 'Connected backends (includes collector)'},
  {id: 'xact_commit', label: 'Commits / second'},
  {id: 'xact_rollback', label: 'Rollbacks / second'},
  {id: 'blks_read', label: 'Blocks read / second'},
  {id: 'blks_hit', label: 'PostgreSQL buffer hits / second'},
  {id: 'tup_returned', label: 'Tuples returned / second'},
  {id: 'tup_fetched', label: 'Tuples fetched / second'},
  {id: 'tup_inserted', label: 'Tuples inserted / second'},
  {id: 'tup_updated', label: 'Tuples updated / second'},
  {id: 'tup_deleted', label: 'Tuples deleted / second'},
  {id: 'temp_files', label: 'Temporary files / second'},
  {id: 'temp_bytes', label: 'Temporary bytes / second'},
  {id: 'deadlocks', label: 'Deadlocks / second'},
]);

/** The databases seen in the retained samples, for the list to choose from. */
export function postgresqlTrendDatabases(snapshot) {
  const choices = new Map();
  for (const sample of (snapshot?.samples || []).slice(-720)) {
    if (!sample.transaction_completed || !['available', 'partial'].includes(sample.status) ||
        sample.groups?.database?.status !== 'available') continue;
    for (const row of sample.groups.database.rows || []) {
      const id = String(row.datid);
      if (/^[1-9][0-9]*$/.test(id) && typeof row.datname === 'string') choices.set(id, row.datname);
    }
  }
  return [...choices].map(([id, name]) => ({id, name})).sort((a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id));
}

/** The newest samples: the host never draws more than the chosen window. */
export const latest = (snapshot, limit) => ({samples: (snapshot?.samples || []).slice(-limit)});
