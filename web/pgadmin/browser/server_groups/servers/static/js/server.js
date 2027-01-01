import {removeSQLConnections} from 'sources/cdeadmin_ui/editors/SQLConnections';
/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import { getNodeListById } from '../../../../static/js/node_ajax';
import ServerSchema from './server.ui';
import { showPostgresqlDashboardEditor, showPostgresqlMonitor, showServerPassword, showEndpointVerification, showProviderWorkspace, showChangeServerPassword, showNamedRestorePoint } from '../../../../../static/js/Dialogs/index';
import _ from 'lodash';
import getApiInstance, { parseApiError } from '../../../../../static/js/api_instance';
import { AllPermissionTypes } from '../../../../static/js/constants';
import endpointProfiles from 'pgadmin.cdeadmin.endpoint_profiles';
import {openProviderObject} from '../../../../static/js/ProviderContextMenu';
import {
  LEGACY_REGISTRATION_RETIRED, LIFECYCLE_EDIT_ENGINES, prefetchEngineDescriptors, reportServerEditorFailure,
  tryOpenServerForm,
} from '../../../../static/js/ProviderObjectEditor';
import {
  beforeOpenProviderDatabase, providerEndpointSessionReady,
  isProviderRegistrationWorkspace,
} from
  'sources/cdeadmin_ui/navigation/providerDatabaseTree';

define('pgadmin.node.server', [
  'sources/gettext', 'sources/url_for',
  'sources/pgadmin', 'pgadmin.browser',
  'pgadmin.user_management.current_user',
  'pgadmin.authenticate.kerberos',
], function(
  gettext, url_for, pgAdmin, pgBrowser,
  current_user, Kerberos,
) {
  const connectionStatusChecks = new WeakMap();

  if (!pgBrowser.Nodes['server']) {
    pgAdmin.Browser.Nodes['server'] = pgAdmin.Browser.Node.extend({
      parent_type: 'server_group',
      type: 'server',
      dialogHelp: url_for('help.static', {'filename': 'server_dialog.html'}),
      label: gettext('Server'),
      width: pgBrowser.stdW.md + 'px',
      canDrop: function(node){
        let serverOwner = node.user_id;
        return !(serverOwner != current_user.id && !_.isUndefined(serverOwner));
      },
      dropAsRemove: true,
      dropPriority: 5,
      refreshParent: function(item) {
        const parent = pgBrowser.tree?.hasParent?.(item) ? pgBrowser.tree.parent(item) : null;
        return Boolean(parent && pgBrowser.tree?.itemData?.(parent)?._type === 'engine_type');
      },
      hasStatistics: true,
      hasCollectiveStatistics: true,
      can_expand: function(d) {
        return (d?.connected && !d?.cde_endpoint) ||
          d?.cde_endpoint === true;
      },
      title: function(d, action) {
        if(action == 'create') {
          return gettext('Register - %s', this.label);
        } else if (action == 'copy') {
          return gettext('Copy Server - %s', d.label);
        }
        return d._label??'';
      },
      copy: function(d) {
        // This function serves the purpose of facilitating modifications
        // during the server copying process.

        // Changing the name of the server to "Copy of <existing name>"
        d.name = gettext('Copy of %s', d.name);
        // If existing server is a shared server from another user then
        // copy this server as a local server for the current user.
        if (d?.shared && d.user_id != current_user?.id) {
          d.gid = null;
          d.user_id = current_user?.id;
          d.shared = false;
          d.server_owner = null;
          d.shared_username = null;
        }
        return d;
      },
      Init: function() {
        /* Avoid multiple registration of same menus */
        if (this.initialized)
          return;

        this.initialized = true;

        pgBrowser.add_menu_category({
          name: 'server', label: gettext('Server'), priority: 1
        });

        pgBrowser.add_menus([{
          // Owner decision 2026-11-10: a PostgreSQL registration may be
          // browsed through the provider tree, chosen per server. The
          // registration keeps its inherited connect and tools.
          name: 'use_provider_tree', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'use_provider_tree',
          priority: 6, label: gettext('Browse with the provider tree'),
          enable: (node) => !node?.cde_endpoint && !node?.cde_provider_tree &&
            node?.cde_profile_id === 'postgresql-native',
        },{
          name: 'use_inherited_tree', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'use_inherited_tree',
          priority: 6, label: gettext('Browse with the inherited object tree'),
          enable: (node) => !node?.cde_endpoint && !!node?.cde_provider_tree &&
            node?.cde_profile_id === 'postgresql-native',
        },{
          name: 'postgresql_monitor', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'open_postgresql_monitor',
          priority: 7, label: gettext('PostgreSQL dashboard...'),
          enable: (node) => !!node?.connected && !node?.cde_endpoint,
        },{
          name: 'postgresql_dashboard_editor', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'open_postgresql_dashboard_editor',
          priority: 9, label: gettext('Edit PostgreSQL dashboard...'),
          enable: (node) => !!node?.connected && !node?.cde_endpoint,
        },{
          name: 'postgresql_monitor_policy', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'open_postgresql_monitor_policy',
          priority: 8, label: gettext('Configure PostgreSQL monitoring...'),
          enable: (node) => !!node?.connected && !node?.cde_endpoint,
        },{
          name: 'create_server_on_engine', node: 'engine_type', module: this,
          applies: ['object', 'context'], callback: 'register_engine_server',
          category: 'register', priority: 1,
          label: gettext('Register server / instance for this connector...'),
          data: {action: 'create'}, enable: 'canCreate',
          permission: AllPermissionTypes.OBJECT_REGISTER_SERVER
        },{
          name: 'disconnect_all_servers', node: 'server_group', module: this,
          applies: ['object','context'], callback: 'disconnect_all_servers',
          priority: 5, label: gettext('Disconnect from all servers'),
          data:{action: 'disconnect_all'}, enable: 'can_disconnect_all'
        },{
          name: 'connect_server', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'connect_server',
          category: 'connect', priority: 4, label: gettext('Connect Server'),
          enable : 'is_not_connected',data: {
            data_disabled: gettext('Database server is already connected.'),
          },
        },{
          name: 'disconnect_server', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'disconnect_server',
          category: 'drop', priority: 5, label: gettext('Disconnect from server'),
          enable : 'is_connected',data: {
            data_disabled: gettext('Database server is already disconnected.'),
          },
        },{
          name: 'verify_cde_endpoint', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'verify_cde_endpoint',
          category: 'connect', priority: 4,
          label: gettext('Verify Endpoint...'),
          enable: function(node) {
            return node?._type === 'server' && node?.cde_endpoint;
          },
        },{
          name: 'browse_cde_endpoint', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'browse_cde_endpoint',
          category: 'connect', priority: 5,
          label: gettext('Browse Resources...'),
          enable: function(node) {
            return node?._type === 'server' && node?.cde_endpoint &&
              node?.runtime_verification_state === 'verified';
          },
        },{
          name: 'manage_cde_databases', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'manage_cde_databases',
          category: 'connect', priority: 6,
          label: gettext('Create / register database...'),
          enable: function(node) {
            return node?._type === 'server' && node?.cde_endpoint &&
              node?.runtime_verification_state === 'verified';
          },
        },{
          name: 'open_cde_data_studio', node: 'server', module: this,
          applies: ['tools', 'context'], callback: 'open_cde_data_studio',
          priority: 5, label: gettext('Open Data Studio...'),
          enable: function(node) {
            return node?._type === 'server' && node?.cde_endpoint &&
              node?.runtime_verification_state === 'verified';
          },
        },{
          name: 'open_cde_semantic_studio', node: 'server', module: this,
          applies: ['tools', 'context'], callback: 'open_cde_semantic_studio',
          priority: 6, label: gettext('Open Cubes & Semantic Models...'),
          enable: function(node) {
            return node?._type === 'server' && (
              (node?.cde_endpoint &&
                node?.runtime_verification_state === 'verified') ||
              (!node?.cde_endpoint && node?.connected)
            );
          },
        },
        {
          name: 'reload_configuration', node: 'server', module: this,
          applies: ['tools', 'context'], callback: 'reload_configuration',
          category: 'reload', priority: 10, label: gettext('Reload Configuration'),
          enable : 'enable_reload_config',data: {
            data_disabled: gettext('Please select a server from the object explorer to reload the configuration files.'),
          },
        },{
          name: 'restore_point', node: 'server', module: this,
          applies: ['tools', 'context'], callback: 'restore_point',
          category: 'restore', priority: 7, label: gettext('Add Named Restore Point...'),
          enable : 'is_applicable',data: {
            data_disabled: gettext('Please select any server from the object explorer to Add Named Restore Point.'),
          },
        },{
          name: 'change_password', node: 'server', module: this,
          applies: ['object'], callback: 'change_password',
          label: gettext('Change Password...'), priority: 10,
          enable : 'is_connected',data: {
            data_disabled: gettext('Please connect server to enable change password.'),
          },
        },{
          name: 'wal_replay_pause', node: 'server', module: this,
          applies: ['tools', 'context'], callback: 'pause_wal_replay',
          category: 'wal_replay_pause', priority: 8, label: gettext('Pause Replay of WAL'),
          enable : 'wal_pause_enabled',data: {
            data_disabled: gettext('Please select a connected database as a Super user and run in Recovery mode to Pause Replay of WAL.'),
          },
        },{
          name: 'wal_replay_resume', node: 'server', module: this,
          applies: ['tools', 'context'], callback: 'resume_wal_replay',
          category: 'wal_replay_resume', priority: 9, label: gettext('Resume Replay of WAL'),
          enable : 'wal_resume_enabled',data: {
            data_disabled: gettext('Please select a connected database as a Super user and run in Recovery mode to Resume Replay of WAL.'),
          },
        },{
          name: 'clear_saved_password', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'clear_saved_password',
          label: gettext('Clear Saved Password'),
          priority: 11,
          enable: function(node) {
            return (node?._type === 'server' &&
              node?.is_password_saved);
          },
        },{
          name: 'clear_sshtunnel_password', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'clear_sshtunnel_password',
          label: gettext('Clear SSH Tunnel Password'),
          priority: 12,
          enable: function(node) {
            return (node?._type === 'server' &&
              node?.is_tunnel_password_saved);
          },
          data: {
            data_disabled: gettext('SSH Tunnel password is not saved for selected server.'),
          },
        }, {
          name: 'postgresql_server_catalog', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'open_postgresql_server_catalog',
          label: gettext('PostgreSQL server catalog SBN...'), priority: 9,
          enable: node => node?.connected && (!node.cde_endpoint || node.cde_profile_id === 'postgresql-native'),
        }, {
          name: 'postgresql_continuity', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'open_postgresql_continuity',
          label: gettext('PostgreSQL physical backup and verification...'), priority: 9,
          enable: node => !node.cde_endpoint || node.cde_profile_id === 'postgresql-native',
        }, {
          name: 'mysql_host', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mysql_host',
          label: gettext('MySQL database-host administration...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mysql_routers', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mysql_routers',
          label: gettext('MySQL Router host and service administration...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mysql_workload', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'open_mysql_workload',
          label: gettext('MySQL workload analysis...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mysql_local_clone', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mysql_local_clone',
          label: gettext('MySQL physical clone...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mysql_binlogs', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mysql_binlogs',
          label: gettext('MySQL binary-log archives...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mysql_raw_binlogs', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mysql_raw_binlogs',
          label: gettext('MySQL raw binary-log archives...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mysql_binlog_replay', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mysql_binlog_replay',
          label: gettext('MySQL binary-log replay...'), priority: 9,
          enable: node => node.cde_profile_id === 'mysql-native',
        }, {
          name: 'mariadb_binlog_replay', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mariadb_binlog_replay',
          label: gettext('MariaDB binary-log replay...'), priority: 9,
          enable: node => node.cde_profile_id === 'mariadb-native',
        }, {
          name: 'mariadb_binlogs', node: 'server', module: this,
          applies: ['object','context'], callback: 'open_mariadb_binlogs',
          label: gettext('MariaDB binary-log archives...'), priority: 9,
          enable: node => node.cde_profile_id === 'mariadb-native',
        }, {
          name: 'copy_server', node: 'server', module: this,
          applies: ['object', 'context'], callback: 'show_obj_properties',
          label: gettext('Copy Server...'), data: {action: 'copy'},
          priority: 4, permission: AllPermissionTypes.OBJECT_REGISTER_SERVER,
        }]);

        _.bindAll(this, 'connection_lost');
        pgBrowser.Events.on(
          'pgadmin:server:connection:lost', this.connection_lost
        );
      },
      is_not_connected: function(node) {
        return node?.cde_endpoint ? !providerEndpointSessionReady(node) : (node && !node.connected);
      },
      canCreate: function(node){
        let serverOwner = node.user_id;
        return (serverOwner == current_user.id || _.isUndefined(serverOwner));

      },
      is_connected: function(node) {
        return node?.cde_endpoint ? providerEndpointSessionReady(node) : node?.connected;
      },
      enable_reload_config: function(node) {
        // Must be connected & is Super user
        return (node?._type == 'server' &&
          node?.connected && node?.user?.is_superuser);
      },
      is_applicable: function(node) {
        // Must be connected & super user & not in recovery mode
        return (node?._type == 'server' &&
          node?.connected && node?.user?.is_superuser
            && !(node.in_recovery??true));
      },
      wal_pause_enabled: function(node) {
        // Must be connected & is Super user & in Recovery mode
        return (node?._type == 'server' &&
          node?.connected && node?.user?.is_superuser
            && node?.in_recovery && !(node?.wal_pause??true));
      },
      wal_resume_enabled: function(node) {
        // Must be connected & is Super user & in Recovery mode
        return (node?._type == 'server' &&
          node?.connected && node?.user?.is_superuser
            && node?.in_recovery && node?.wal_pause);
      },
      can_disconnect_all: function(node, item) {
        return _.some(item.children, (child) => pgAdmin.Browser.tree.getData(child).connected);
      },
      callbacks: {
        /*
         * Owner direction 2026-11-12: one registration path. A server's Properties (edit, and its
         * Alt+Shift+E shortcut) and Copy Server open the descriptor Server editor for every engine
         * in LEGACY_REGISTRATION_RETIRED; a host that cannot open reports instead of falling back.
         * Other actions keep the shared node behaviour.
         */
        show_obj_properties: function(args, item) {
          const tree = pgBrowser.tree;
          const nodeItem = args?.item || item || tree.selected();
          const nodeData = nodeItem ? tree.itemData(nodeItem) : undefined;
          const engine = nodeData?.cde_engine_id;
          const action = args?.action;
          const base = () => pgAdmin.Browser.Node.callbacks.show_obj_properties.call(this, args, item);
          if(nodeData?._type !== 'server' || !engine || !LEGACY_REGISTRATION_RETIRED.has(engine) ||
            !['edit', 'copy'].includes(action)) {
            return base();
          }
          const report = (error) => reportServerEditorFailure(engine, error?.message || String(error));
          if(action === 'edit') {
            return tryOpenServerForm({item: nodeItem, mode: 'alter', engine, profileId: nodeData.cde_profile_id,
              verifyNow: 'auto', applyLabel: gettext('Apply Changes'),
              panelTitle: gettext('Server Properties — %s', nodeData.label || nodeData._label)})
              .then((opened) => opened || report(gettext('server form unavailable'))).catch(report);
          }
          // Copy: register a new endpoint under the same group, prefilled from this one's registration.
          let groupItem = nodeItem;
          while(groupItem && tree.itemData(groupItem)?._type !== 'server_group') {
            groupItem = tree.hasParent(groupItem) ? tree.parent(groupItem) : null;
          }
          if(!groupItem) return report(gettext('server group not found'));
          return getApiInstance().get(this.generate_url(nodeItem, 'obj', nodeData, true))
            .then(({data}) => {
              const initialData = _.omit(data, ['id', '_id', 'connected', 'version', 'server_owner',
                'gss_authenticated', 'gss_encrypted', 'connection_string', 'password', 'tunnel_password']);
              initialData.name = gettext('Copy of %s', data.name || nodeData.label);
              // Tags come back display-shaped (old_text marks an edited row); a copy starts them fresh.
              if(Array.isArray(initialData.tags)) {
                initialData.tags = initialData.tags.map((tag) => _.omit(tag, ['old_text']));
              }
              return tryOpenServerForm({item: groupItem, mode: 'create', engine, profileId: nodeData.cde_profile_id,
                initialData, intent: 'endpoint', verifyNow: Boolean(data.cde_verify_now),
                panelTitle: gettext('Copy %s', nodeData.label || nodeData._label)});
            })
            .then((opened) => opened || report(gettext('server form unavailable'))).catch(report);
        },
        /*
         * Remove Server for an engine whose registration changes pass the provider lifecycle
         * (MySQL): the servers delete refuses it, so after the same confirmation the removal goes
         * through the endpoint's workspace action, confirmed with the registration's own name.
         */
        delete_obj: function(args, item) {
          const tree = pgBrowser.tree;
          const nodeItem = args?.item || item || tree.selected();
          const nodeData = nodeItem ? tree.itemData(nodeItem) : undefined;
          if(nodeData?._type !== 'server' || !LIFECYCLE_EDIT_ENGINES.has(nodeData.cde_engine_id)) {
            return pgAdmin.Browser.Node.callbacks.delete_obj.call(this, args, item);
          }
          const label = nodeData.label || nodeData._label;
          pgAdmin.Browser.notifier.confirmDelete(gettext('Remove Server?'),
            gettext('Are you sure you want to remove the server <b>"%s"</b>?', _.escape(label)),
            () => {
              const api = getApiInstance();
              api.get(this.generate_url(nodeItem, 'obj', nodeData, true))
                .then(({data}) => api.post(this.generate_url(nodeItem, 'cde_workspace', nodeData, true),
                  {action: 'endpoint_profile_remove', request: {confirmation: data.name}}))
                .then(({data: res}) => {
                  if(res?.success === 0) throw new Error(res.errormsg || res.info);
                  const parentItem = tree.hasParent?.(nodeItem) ? tree.parent(nodeItem) : null;
                  if (parentItem && tree.itemData?.(parentItem)?._type === 'engine_type') {
                    pgBrowser.Events.trigger('pgadmin:browser:tree:refresh', parentItem, {openIfClosed: true});
                    setTimeout(() => tree.select?.(parentItem), 10);
                  } else {
                    pgBrowser.removeTreeNode(nodeItem, true);
                  }
                })
                .catch((error) => pgAdmin.Browser.notifier.alertText(
                  gettext('Error removing server: "%s"', label),
                  error?.response?.data?.errormsg || error?.message || String(error)));
            }, () => {}, gettext('Remove'), gettext('Cancel'));
        },
        open_postgresql_dashboard_editor: function(args) {
          const node = pgBrowser.tree.itemData(args?.item || pgBrowser.tree.selected());
          showPostgresqlDashboardEditor(Number(node._id));
        },
        open_postgresql_monitor: function(args) {
          const node = pgBrowser.tree.itemData(args?.item || pgBrowser.tree.selected());
          showPostgresqlMonitor(node._id, undefined, node.label || node._label);
        },
        open_postgresql_monitor_policy: function(args) {
          const node = pgBrowser.tree.itemData(args?.item || pgBrowser.tree.selected());
          showPostgresqlMonitor(node._id, undefined, node.label || node._label, true);
        },
        register_engine_server: function(args) {
          const tree = pgBrowser.tree;
          if (!tree) return false;
          let item = args?.item || tree.selected?.();
          const selected = item ? tree.itemData?.(item) : undefined;
          const registrationContext = args?.registrationContext || {};
          let engineId =
            args?.engineId ||
            registrationContext.engine_id ||
            selected?.engine_id ||
            selected?.cde_engine_id;
          if (!engineId && selected?.cde_profile_id) {
            engineId = endpointProfiles.get(
              selected.cde_profile_id)?.engine_id;
          }
          if (!engineId && registrationContext.profile_id) {
            engineId = endpointProfiles.get(
              registrationContext.profile_id)?.engine_id;
          }
          if (!engineId) return false;
          if (engineId === 'opensearch_sql_ppl') engineId = 'opensearch';
          const profiles = endpointProfiles.interfaces(engineId);
          if (!profiles.length) return false;
          while (item && tree.itemData?.(item)?._type !== 'server_group') {
            item = tree.hasParent?.(item) ? tree.parent(item) : null;
          }
          if (!item) {
            const rootItems = tree.children?.() || [];
            item =
              rootItems.find((c) => tree.itemData?.(c)?._type === 'server_group') ||
              rootItems[0] ||
              null;
          }
          if (!item) return false;
          const profile = profiles.find((candidate) =>
            candidate.profile_id === registrationContext.profile_id) ||
            profiles.find((candidate) =>
              candidate.profile_id === selected?.cde_profile_id) || profiles[0];
          const registrationIntent =
            registrationContext.registration_intent || 'endpoint';
          const intentTitles = {
            create_database: gettext('Create %s database',
              profile.engine_display_name || profile.display_name),
            register_existing: gettext('Register existing %s database',
              profile.engine_display_name || profile.display_name),
            endpoint: gettext('Register %s server / instance',
              profile.engine_display_name || profile.display_name),
          };
          const initialData = {
            name: registrationContext.name || gettext('%s on localhost',
              profile.engine_display_name || profile.display_name),
            cde_profile_id: profile.profile_id,
            cde_registration_intent: registrationIntent,
            host: profile.route_kind === 'network' ?
              (registrationContext.host || 'localhost') : '',
            port: registrationContext.port || profile.default_port,
            db: registrationContext.database || '',
            ...(registrationContext.username ? {username: registrationContext.username} : {}),
            connect_now: false,
          };
          const panelTitle = args?.panelTitle || intentTitles[registrationIntent] ||
            intentTitles.endpoint;
          const legacy = () => pgAdmin.Browser.Node.callbacks.show_obj_properties.call(
            this, {action: 'create', item, initialData, panelTitle}
          );
          // Owner direction 2026-11-12: every intent (endpoint, register an existing database file,
          // create a database file) opens the descriptor Server editor; the host carries the
          // intent in the registration envelope.
          // Retired engines (see LEGACY_REGISTRATION_RETIRED): no legacy fallback, report instead.
          // LEGACY-FALLBACK (restore by uncommenting and removing the engine from the set):
          //   .then((opened) => { if(!opened) legacy(); }).catch(() => legacy());
          const retired = LEGACY_REGISTRATION_RETIRED.has(profile.engine_id);
          tryOpenServerForm({
            item, mode: 'create', engine: profile.engine_id, profileId: profile.profile_id,
            initialData, intent: registrationIntent, verifyNow: 'auto', panelTitle,
            applyLabel: args?.applyLabel,
          }).then((opened) => {
            if(opened) return;
            if(retired) reportServerEditorFailure(profile.engine_id, gettext('server form unavailable'));
            else legacy();
          }).catch((error) => {
            if(retired) reportServerEditorFailure(profile.engine_id, error?.message || String(error));
            else legacy();
          });
          return false;
        },
        browse_cde_endpoint: function(args) {
          return this.open_cde_workspace(args, 'resources');
        },
        manage_cde_databases: function(args) {
          return this.open_cde_workspace(args, 'connections');
        },
        open_cde_data_studio: function(args) {
          return this.open_cde_workspace(args, 'studio');
        },
        open_cde_semantic_studio: function(args) {
          return this.open_cde_workspace(args, 'semantic');
        },
        open_cde_workspace: function(args, initialTab, initialContext={}) {
          const tree = pgBrowser.tree;
          const item = args?.item || tree.selected();
          const data = item ? tree.itemData(item) : undefined;
          const providerReady = providerEndpointSessionReady(data);
          const localProfile = data?.cde_endpoint &&
            (isProviderRegistrationWorkspace(initialTab, initialContext) ||
              initialTab === 'sqlite-recovery' && data.cde_profile_id === 'sqlite-native');
          // A connected inherited PostgreSQL server serves these provider
          // workspace tabs (database.js opens them directly; M2 2026-11-10
          // adds the provider-tree database openers).
          const postgresReady = ['semantic', 'studio', 'export', 'postgresql-test-data',
            'postgresql-large-object-files', 'administration'].includes(initialTab) &&
            !data?.cde_endpoint && data?.connected;
          if (!providerReady && !postgresReady && !localProfile) {
            if(data?.cde_endpoint) {
              let verifyTitle = gettext('Verify Endpoint');
              if (initialTab === 'connections' &&
                  ['define', 'attach'].includes(initialContext.database_mode)) {
                verifyTitle = gettext('Authenticate Server to Register Database');
              } else if (initialTab === 'connections' &&
                  initialContext.database_mode === 'create') {
                verifyTitle = gettext('Authenticate Server to Create Database');
              }
              this.callbacks.verify_cde_endpoint.call(this, {
                item,
                title: verifyTitle,
                onSuccess: ()=>this.callbacks.open_cde_workspace.call(
                  this, {item}, initialTab, initialContext
                ),
              });
            }
            return false;
          }
          let title = gettext('ScratchBird Studio - %s', data.label || data._label);
          if(initialContext.task_title) {
            title = gettext('%s — %s', initialContext.task_title,
              data.label || data._label);
          }
          if (initialTab === 'connections' &&
              initialContext.database_mode) {
            const profile = endpointProfiles.get(data.cde_profile_id);
            const engineName = profile?.engine_display_name ||
              profile?.display_name || data.cde_engine_id;
            const noun = profile?.form_contract?.database?.noun ||
              gettext('database');
            const actionTitles = {
              attach: gettext('Register existing'),
              define: gettext('Register existing'),
              connect: gettext('Connect to'),
              create: gettext('Create'),
              edit: gettext('Edit'),
              alter: gettext('Alter'),
              drop: gettext('Drop'),
              recreate_empty: gettext('Recreate empty'),
              remove: gettext('Remove registration for'),
            };
            title = gettext('%s %s %s — %s',
              actionTitles[initialContext.database_mode] || gettext('Manage'),
              engineName, noun, data.label || data._label);
          }
          if (initialTab === 'connections' && initialContext.server_mode) {
            const profile = endpointProfiles.get(data.cde_profile_id);
            const engineName = profile?.engine_display_name ||
              profile?.display_name || data.cde_engine_id;
            const serverAction = initialContext.server_mode === 'remove' ?
              gettext('Remove') : gettext('Edit');
            title = gettext('%s %s endpoint — %s', serverAction, engineName,
              data.label || data._label);
          }
          showProviderWorkspace(
            title, this, data, item, initialTab, initialContext,
            () => pgBrowser.removeTreeNode(item, true)
          );
          return false;
        },
        open_postgresql_continuity: function(args) {
          const item = args?.item || pgBrowser.tree.selected();
          const data = pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('PostgreSQL physical backup and verification'), this, data, item, 'postgresql-continuity');
          return false;
        },
        open_mysql_workload: function(args) {
          const item = args?.item || pgBrowser.tree.selected();
          const data = pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL workload analysis'), this, data, item, 'mysql-workload');
          return false;
        },
        open_mysql_host: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL database-host administration'),this,data,item,'mysql-host');
          return false;
        },
        open_mysql_routers: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL Router host and service administration'),this,data,item,'mysql-routers');
          return false;
        },
        open_mysql_physical: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL physical backups'),this,data,item,'mysql-physical');
          return false;
        },
        open_mysql_local_clone: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL physical clone'),this,data,item,'mysql-clone');
          return false;
        },
        open_mysql_binlogs: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL binary-log archives'),this,data,item,'mysql-binlogs');
          return false;
        },
        open_mysql_instance_backups: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL full-instance backups'),this,data,item,'mysql-instance-backups');
          return false;
        },
        open_mysql_instance_restores: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL full-instance restores'),this,data,item,'mysql-instance-restores');
          return false;
        },
        open_mysql_sandboxes: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL local sandboxes'),this,data,item,'mysql-sandboxes');
          return false;
        },
        open_mysql_topologies: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL native topologies'),this,data,item,'mysql-topologies');
          return false;
        },
        open_mysql_raw_binlogs: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL raw binary-log archives'),this,data,item,'mysql-raw-binlogs');
          return false;
        },
        open_mysql_binlog_replay: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MySQL binary-log replay'),this,data,item,'mysql-binlog-replay');
          return false;
        },
        open_mariadb_binlog_replay: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MariaDB binary-log replay'),this,data,item,'mariadb-binlog-replay');
          return false;
        },
        open_mariadb_binlogs: function(args) {
          const item=args?.item || pgBrowser.tree.selected();
          const data=pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('MariaDB binary-log archives'),this,data,item,'mariadb-binlogs');
          return false;
        },
        open_postgresql_server_catalog: function(args) {
          const item = args?.item || pgBrowser.tree.selected();
          const data = pgBrowser.tree.itemData(item);
          showProviderWorkspace(gettext('PostgreSQL server catalog SBN'), this, data, item, 'export', {server_catalog: true});
          return false;
        },
        register_cde_sql_connection: function({item, databaseItem}) {
          const tree = pgBrowser.tree;
          const data = tree.itemData(item);
          const database = tree.itemData(databaseItem);
          showProviderWorkspace('SQL', this, data, item, 'studio', {
            database_target_id: database._id, display_name: database.label || database._label,
          }, undefined, true);
        },
        verify_cde_endpoint: function(args) {
          const input = args || {};
          const node = this;
          const tree = pgBrowser.tree;
          const item = input.item || tree.selected();
          const data = item ? tree.itemData(item) : undefined;
          if (!data?.cde_endpoint) {
            return false;
          }
          showEndpointVerification(
            input.title || gettext('Verify Endpoint'), node, data, tree, item,
            (response) => {
              data.runtime_verification_state =
                response.data.runtime_verification_state;
              if (response.data.verified_runtime_version) {
                data.verified_runtime_version = response.data.verified_runtime_version;
              }
              if (response.data.username || response.data.connected_as) {
                data.username = response.data.username || response.data.connected_as;
              }
              data.is_password_saved = response.data.is_password_saved;
              data.cde_session_authenticated = true;
              // Load the engine's descriptors now: the context menus add their create/edit/drop entries from them.
              prefetchEngineDescriptors(data, item);
              // Re-enable server actions that were gated solely on endpoint verification,
              // while respecting any engine-level database create_form restriction.
              const verifiedProfile = endpointProfiles?.get?.(data.cde_profile_id);
              const createForm = verifiedProfile?.form_contract?.database?.forms?.create;
              (data.cde_context_actions || []).forEach(action => {
                if (['Endpoint is not verified.', 'Verify this endpoint before using it.'].includes(action.disabled_reason)) {
                  if (String(action.command_id).endsWith('.create_database') && createForm?.supported === false) {
                    action.enabled = false;
                    action.disabled_reason = createForm.disabled_reason || '';
                  } else {
                    action.enabled = true;
                    action.disabled_reason = '';
                  }
                }
              });
              if (!input.databaseTargetId) showProviderWorkspace(
                'SQL', node, data, item, 'studio', {}, undefined, true
              );
              // `connected` enables inherited PostgreSQL dashboard polling.
              // Provider readiness has its own state and must not enable it.
              data.connected = false;
              if (response.data.icon) {
                data.icon = response.data.icon;
                tree.addIcon(item, {icon: response.data.icon});
              }
              pgAdmin.Browser.Events?.trigger?.('pgadmin:browser:node:updated', item, data, data);
              pgAdmin.Browser.notifier.success(response.info);
              if (!input.openOnSuccessItem) {
                this.callbacks.refresh.call(this, null, item);
              }
              if (typeof input.onSuccess === 'function') {
                input.onSuccess(response);
              }
              if (input.openOnSuccess) {
                setTimeout(() => {
                  const target = input.openOnSuccessItem || item;
                  tree.select(target);
                  tree.open(target);
                }, 100);
              }
            },
            (error) => pgAdmin.Browser.notifier.pgRespErrorNotify(error),
            input.databaseTargetId,
          );
          return false;
        },
        /* Connect the server */
        connect_server: function(args){
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;

          if (d?.cde_endpoint) return this.callbacks.verify_cde_endpoint.call(this, {item: i});
          if (d) {
            connect_to_server(obj, d, t, i, false);
          }
          return false;
        },
        /* Disconnect the server */
        disconnect_server: function(args) {
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = 'item' in input ? input.item : t.selected(),
            d = i ? t.itemData(i) : undefined;
          if (d) {
            disconnect_from_server(obj, d, t, i, true);
          }
          return false;
        },
        disconnect_all_servers: function(args, item) {
          let children = item.children ?? [],
            obj = this,
            t = pgBrowser.tree;
          if (children) {
            pgAdmin.Browser.notifier.confirm(
              gettext('Disconnect from all servers'),
              gettext('Are you sure you want to disconnect from all servers?'),
              function() {
                _.forEach(children, function(child) {
                  let data = pgAdmin.Browser.tree.getData(child);
                  if (data.connected) {
                    disconnect_from_server(obj, data, t, child, false);
                  }
                });
                t.deselect(item);
                setTimeout(() => {
                  t.select(item);
                }, 100);
              },
              function() { return true;},
              gettext('Disconnect'),
              gettext('Cancel'),
              'disconnect'
            );
          }
          return false;
        },
        /* Connect the server (if not connected), before opening this node */
        beforeopen: function(item, data) {

          if(!data || data._type != 'server') {
            return false;
          }

          const pendingStatus = connectionStatusChecks.get(item);
          if (pendingStatus) {
            return pendingStatus.then((ready) => ready &&
              this.callbacks.beforeopen.call(this, item, data));
          }

          pgBrowser.tree.addIcon(item, {icon: data.icon});
          if (data.cde_endpoint) {
            // The server branch is locally registered metadata and remains
            // browsable while its runtime is offline. Verification is
            // deferred until a database/resource workspace is opened.
            return true;
          }
          if (!data.connected) {
            connect_to_server(this, data, pgBrowser.tree, item, false);

            return false;
          }
          return true;
        },
        added: function(item, data) {

          pgBrowser.serverInfo = pgBrowser.serverInfo || {};
          pgBrowser.serverInfo[data._id] = _.extend({}, data);

          // Call added method of node.js
          pgAdmin.Browser.Node.callbacks.added.apply(this, arguments);

          // Check the database server against supported version.
          checkSupportedVersion(data.version);

          if(data.was_connected) {
            fetch_connection_status(this, data, pgBrowser.tree, item);
          }
          return true;
        },
        /* Reload configuration */
        reload_configuration: function(args){
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i ? t.itemData(i) : undefined;

          if (d) {
            pgAdmin.Browser.notifier.confirm(
              gettext('Reload server configuration'),
              gettext('Are you sure you want to reload the server configuration on %s?', d.label),
              function() {
                getApiInstance().get(
                  obj.generate_url(i, 'reload', d, true),
                ).then(({data: res})=> {
                  if (res.data.status) {
                    pgAdmin.Browser.notifier.success(res.data.result);
                  }
                  else {
                    pgAdmin.Browser.notifier.errorText(res.data.result);
                  }
                }).catch(function(error) {
                  pgAdmin.Browser.notifier.pgRespErrorNotify(error);
                  t.unload(i);
                });
              },
              function() { return true; },
            );
          }

          return false;
        },
        /* Add restore point */
        restore_point: function(args) {
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;

          if (!d)
            return false;

          showNamedRestorePoint(gettext('Restore point name'), d, obj, i);
        },

        /* Change password */
        change_password: function(args){
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined,
            is_pgpass_file_used = false,
            check_pgpass_url = obj.generate_url(i, 'check_pgpass', d, true);

          if (d) {
            // Call to check if server is using pgpass file or not
            getApiInstance().get(
              check_pgpass_url
            ).then(({data: res})=> {
              if (res.success && res.data.is_pgpass) {
                is_pgpass_file_used = true;
              }
              showChangeServerPassword(gettext('Change Password'), d, obj, i, is_pgpass_file_used);
            }).catch(function(error) {
              pgAdmin.Browser.notifier.pgRespErrorNotify(error);
            });
          }

          return false;
        },

        on_done: function(res, t, i) {
          if (res.success == 1) {
            pgAdmin.Browser.notifier.success(res.info);
            t.itemData(i).wal_pause=res.data.wal_pause;
            t.deselect(i);
            // Fetch updated data from server
            setTimeout(function() {
              t.select(i);
            }, 10);
          }
        },

        /* Pause WAL Replay */
        pause_wal_replay: function(args) {
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;

          if (!d)
            return false;

          getApiInstance().delete(
            obj.generate_url(i, 'wal_replay' , d, true)
          ).then(({data: res})=> {
            obj.callbacks.on_done(res, t, i);
          }).catch(function(error) {
            pgAdmin.Browser.notifier.pgRespErrorNotify(error);
            t.unload(i);
          });
        },

        /* Resume WAL Replay */
        resume_wal_replay: function(args) {
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;

          if (!d)
            return false;

          getApiInstance().put(
            obj.generate_url(i, 'wal_replay' , d, true)
          ).then(({data: res})=> {
            obj.callbacks.on_done(res, t, i);
          }).catch(function(error) {
            pgAdmin.Browser.notifier.pgRespErrorNotify(error);
            t.unload(i);
          });
        },

        /* Cleat saved database server password */
        use_provider_tree: function(args) {
          return this.callbacks.choose_object_tree.call(this, args, true);
        },
        use_inherited_tree: function(args) {
          return this.callbacks.choose_object_tree.call(this, args, false);
        },
        choose_object_tree: function(args, enabled) {
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i ? t.itemData(i) : undefined;
          if (!d) return;
          getApiInstance().put(
            obj.generate_url(i, 'provider_tree', d, true), {enabled}
          ).then(({data: res}) => {
            if (res.success == 1) {
              pgAdmin.Browser.notifier.success(res.info);
              t.itemData(i).cde_provider_tree = res.data.cde_provider_tree;
              // Reload the branch so the chosen tree is served.
              obj.callbacks.refresh.call(obj, null, i);
            } else {
              pgAdmin.Browser.notifier.errorText(res.info);
            }
          }).catch(function(error) {
            pgAdmin.Browser.notifier.pgRespErrorNotify(error);
          });
        },
        clear_saved_password: function(args){
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;

          if (d) {
            pgAdmin.Browser.notifier.confirm(
              gettext('Clear saved password'),
              gettext('Are you sure you want to clear the saved password for server %s?', d.label),
              function() {
                getApiInstance().put(
                  obj.generate_url(i, 'clear_saved_password' , d, true)
                ).then(({data: res})=> {
                  if (res.success == 1) {
                    pgAdmin.Browser.notifier.success(res.info);
                    t.itemData(i).is_password_saved=res.data.is_password_saved;
                    obj.callbacks.refresh.call(obj, null, i);
                  }
                  else {
                    pgAdmin.Browser.notifier.errorText(res.info);
                  }
                }).catch(function(error) {
                  pgAdmin.Browser.notifier.pgRespErrorNotify(error);
                });
              },
              function() { return true; }
            );
          }

          return false;
        },

        /* Reset stored ssh tunnel  password */
        clear_sshtunnel_password: function(args){
          let input = args || {},
            obj = this,
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;

          if (d) {
            pgAdmin.Browser.notifier.confirm(
              gettext('Clear SSH Tunnel password'),
              gettext('Are you sure you want to clear the saved password of SSH Tunnel for server %s?', d.label),
              function() {
                getApiInstance().put(
                  obj.generate_url(i, 'clear_sshtunnel_password' , d, true)
                ).then(({data: res})=> {
                  if (res.success == 1) {
                    pgAdmin.Browser.notifier.success(res.info);
                    t.itemData(i).is_tunnel_password_saved=res.data.is_tunnel_password_saved;
                  }
                  else {
                    pgAdmin.Browser.notifier.errorText(res.info);
                  }
                }).catch(function(error) {
                  pgAdmin.Browser.notifier.pgRespErrorNotify(error);
                });
              },
              function() { return true; }
            );
          }

          return false;
        },
        /* Open psql tool for server*/
        server_psql_tool: function(args) {
          let input = args || {},
            t = pgBrowser.tree,
            i = input.item || t.selected(),
            d = i  ? t.itemData(i) : undefined;
          pgBrowser.psql.psql_tool(d, i, true);
        }
      },
      getSchema: (treeNodeInfo, itemNodeData, initialData)=>{
        const initialProfile = endpointProfiles.get(
          initialData?.cde_profile_id || itemNodeData?.cde_profile_id
        );
        let engineId = initialProfile?.engine_id ||
          itemNodeData?.cde_engine_id;
        if (engineId === 'opensearch_sql_ppl') engineId = 'opensearch';
        return new ServerSchema(
          getNodeListById(pgBrowser.Nodes['server_group'], treeNodeInfo, itemNodeData, {},
          // Filter out shared servers group, it should not be visible.
            (server)=> !server.is_shared),
          itemNodeData.user_id,
          {
            gid: treeNodeInfo['server_group']._id,
            ...(initialData || {}),
          },
          {engineId, profileId: initialProfile?.profile_id}
        );
      },
      connection_lost: function(i, resp) {
        if (pgBrowser.tree) {
          let t = pgBrowser.tree,
            d = i && t.itemData(i),
            self = this;

          while (d?._type != 'server') {
            i = t.parent(i);
            d = i && t.itemData(i);
          }

          if (i && d?._type == 'server') {
            if (_.isUndefined(d.is_connecting) || !d.is_connecting) {
              d.is_connecting = true;

              let disconnect = function(_sid) {
                if (d._id == _sid) {
                  d.is_connecting = false;
                  // Stop listening to the connection cancellation event
                  pgBrowser.Events.off(
                    'pgadmin:server:connect:cancelled', disconnect
                  );

                  // Connection to the database will also be cancelled
                  pgBrowser.Events.trigger(
                    'pgadmin:database:connect:cancelled',_sid,
                    resp.data.database || d.db
                  );

                  // Make sure - the server is disconnected properly
                  pgBrowser.Events.trigger(
                    'pgadmin:server:disconnect',
                    {item: i, data: d}, false
                  );
                }
              };

              // Listen for the server connection cancellation event
              pgBrowser.Events.on(
                'pgadmin:server:connect:cancelled', disconnect
              );
              pgAdmin.Browser.notifier.confirm(
                gettext('Connection lost'),
                gettext('Would you like to reconnect to the database?'),
                function() {
                  connect_to_server(self, d, t, i, true);
                },
                function() {
                  d.is_connecting = false;
                  t.unload(i);
                  t.addIcon(i, {icon: 'icon-database-not-connected'});
                  pgBrowser.Events.trigger(
                    'pgadmin:server:connect:cancelled', i, d, self
                  );
                  t.select(i);
                });
            }
          }
        }
      },
    });

    let checkSupportedVersion = function (version, info) {
      if (!_.isUndefined(version) && !_.isNull(version) && version < 100000) {
        pgAdmin.Browser.notifier.warning(gettext('You have connected to a server version that is older ' +
          'than is supported by ScratchBird Studio. This may cause ScratchBird Studio to behave in strange and ' +
          'unpredictable ways. Or a plague of frogs. Either way, you have been warned!') +
          '<br /><br />' + gettext('Server connected'), null);
      } else if (!_.isUndefined(info) && !_.isNull(info)) {
        pgAdmin.Browser.notifier.success(info);
      }
    };

    let connect_to_server = function(obj, data, tree, item, reconnect) {
      // Provider endpoints are verified by their own adapter. They must never
      // enter the inherited PostgreSQL connection or password-dialog path.
      if (data?.cde_endpoint) {
        obj.callbacks.verify_cde_endpoint.call(obj, {
          item, openOnSuccess: true,
        });
        return;
      }
      // Open properties dialog in edit mode
      let server_url = obj.generate_url(item, 'obj', data, true);
      // Fetch the updated data
      getApiInstance().get(server_url)
        .then(({data: res})=>{
          if (res.shared && _.isNull(res.username) && data.user_id != current_user.id) {
            if (!res.service) {
              pgAdmin.Browser.Node.callbacks.show_obj_properties.call(
                pgAdmin.Browser.Nodes[tree.itemData(item)._type], {action: 'edit', 'item': item}
              );
              data.is_connecting = false;
              tree.unload(item);
              tree.addIcon(item, {icon: 'icon-shared-server-not-connected'});
              pgAdmin.Browser.notifier.info('Please enter the server details to connect to the server. This server is a shared server.');
            } else {
              data.is_connecting = false;
              tree.unload(item);
              tree.addIcon(item, {icon: 'icon-shared-server-not-connected'});
            }
          }
          else if (res.cloud_status == -1) {
            pgAdmin.Browser.BgProcessManager.recheckCloudServer(data._id);
          }
        })
        .then(()=>{
          data.is_connecting = false;
        });

      let wasConnected = reconnect || data.connected,
        onFailure = function(
          error, errormsg, _node, _data, _tree, _item, _wasConnected
        ) {
          data.connected = false;

          // It should be attempt to reconnect.
          // Let's not change the status of the tree node now.
          if (!_wasConnected) {
            tree.close(_item);
            if (_data.shared && pgAdmin.server_mode == 'True'){
              tree.addIcon(_item, {icon: 'icon-shared-server-not-connected'});
            }else{
              tree.addIcon(_item, {icon: 'icon-server-not-connected'});
            }

          }
          if (error.response?.status != 200 && error.response?.request?.responseText?.search('Ticket expired') !== -1) {
            tree.addIcon(_item, {icon: 'icon-server-connecting'});
            let fetchTicket = Kerberos.fetch_ticket();
            fetchTicket.then(
              function() {
                connect_to_server(_node, _data, _tree, _item, _wasConnected);
              },
              function() {
                tree.addIcon(_item, {icon: 'icon-server-not-connected'});
                pgAdmin.Browser.notifier.pgNotifier('error', error, 'Connection error', gettext('Connect to server.'));
              }
            );
          } else {
            pgAdmin.Browser.notifier.pgNotifier('error', error, errormsg, function(msg) {
              setTimeout(function() {
                if (msg == 'CRYPTKEY_SET') {
                  connect_to_server(_node, _data, _tree, _item, _wasConnected);
                } else if (msg != 'CRYPTKEY_NOT_SET') {
                  showServerPassword(
                    gettext('Connect to Server'),
                    msg, _node, _data, _tree, _item, _wasConnected, onSuccess,
                    onFailure, onCancel
                  );
                }
              }, 100);
            });
          }
        },
        onSuccess = function(res, node, _data, _tree, _item, _wasConnected) {
          if (res?.data) {
            if (typeof res.data.icon == 'string') {
              _tree.removeIcon(_item);
              _data.icon = res.data.icon;
              _tree.addIcon(_item, {icon: _data.icon});
            }

            _.extend(_data, res.data);
            _data.is_connecting = false;

            let serverInfo = pgBrowser.serverInfo =
              pgBrowser.serverInfo || {};
            serverInfo[_data._id] = _.extend({}, _data);

            // Check the database server against supported version.
            checkSupportedVersion(_data.version, res.info);

            // Generate the event that server is connected
            pgBrowser.Events.trigger(
              'pgadmin:server:connected', _data._id, _item, _data
            );
            // Generate the event that database is connected
            pgBrowser.Events.trigger(
              'pgadmin:database:connected', _item, _data
            );

            // Load dashboard
            pgBrowser.Events.trigger('pgadmin-browser:tree:selected', _item, _data, node);

            /* Call enable/disable menu function after database is connected.
             To make sure all the menus for database is in the right state */
            pgBrowser.enable_disable_menus(_item);

            /* Below code is added to show the error message if
               connection is successful, but there is an error to
               run the post connection sql queries. The backend has
               already HTML-escaped the driver-returned text in
               execute_post_connection_sql, so HTML-mode rendering
               here decodes the entities to literal text. A
               malicious PostgreSQL ErrorResponse therefore appears
               as readable text, not executable markup. */
            if (res?.errormsg) {
              pgAdmin.Browser.notifier.error(res.errormsg, null);
            }

            // We're not reconnecting
            if (!_wasConnected) {
              _tree.setInode(_item);

              setTimeout(function() {
                _tree.select(_item);
                _tree.open(_item);
              }, 10);
            } else {
              // We just need to refresh the tree now.
              setTimeout(function() {
                node.callbacks.refresh.apply(node, [true]);
              }, 10);
            }
          }
        };

      let onCancel = function(_tree, _item, _data, _status) {
        _data.is_connecting = false;
        _tree.unload(_item);
        _tree.removeIcon(_item);
        if (_data.shared && pgAdmin.server_mode == 'True'){
          _tree.addIcon(_item, {icon: 'icon-shared-server-not-connected'});
        }else{
          _tree.addIcon(_item, {icon: 'icon-server-not-connected'});
        }
        obj.trigger('connect:cancelled', data._id, data.db, obj, _item, _data);
        pgBrowser.Events.trigger(
          'pgadmin:server:connect:cancelled', data._id, _item, _data, obj
        );
        pgBrowser.Events.trigger(
          'pgadmin:database:connect:cancelled', data._id, data.db, _item, _data, obj
        );
        if (_status) {
          _tree.select(_item);
        }
      };

      /* Wait till the existing request completes */
      if(data.is_connecting || data.cloud_status == -1) {
        return;
      }
      data.is_connecting = true;
      tree.setLeaf(item);
      tree.removeIcon(item);
      tree.addIcon(item, {icon: 'icon-server-connecting'});
      let url = obj.generate_url(item, 'connect', data, true);
      getApiInstance().post(url)
        .then(({data: res})=>{
          if (res.success == 1) {
            return onSuccess(
              res, obj, data, tree, item, wasConnected
            );
          }
        })
        .catch((error)=>{
          return onFailure(
            error, parseApiError(error), obj, data, tree, item, wasConnected
          );
        })
        .then(()=>{
          data.is_connecting = false;
        });
    };
    let fetch_connection_status = function(obj, data, tree, item) {
      let url = obj.generate_url(item, 'connect', data, true);

      tree.setLeaf(item);
      tree.removeIcon(item);
      tree.addIcon(item, {icon: 'icon-server-connecting'});

      const check = getApiInstance().get(url)
        .then(async ({data: res})=>{
          await tree.setInode(item);
          if (res?.data) {
            if (typeof res.data.icon == 'string') {
              tree.removeIcon(item);
              data.icon = res.data.icon;
              tree.addIcon(item, {icon: data.icon});
            }
            _.extend(data, res.data);

            let serverInfo = pgBrowser.serverInfo = pgBrowser.serverInfo || {};
            serverInfo[data._id] = _.extend({}, data);

            if(data.errmsg) {
              pgAdmin.Browser.notifier.errorText(data.errmsg);
            }
            // Generate the event that server is connected
            pgBrowser.Events.trigger(
              'pgadmin:server:connected', data._id, item, data
            );
            return true;
          }
          return false;
        })
        .catch(async (error)=>{
          await tree.setInode(item);
          if (data.shared && pgAdmin.server_mode == 'True'){
            tree.addIcon(item, {icon: 'icon-shared-server-not-connected'});
          }else{
            tree.addIcon(item, {icon: 'icon-server-not-connected'});
          }
          pgAdmin.Browser.notifier.pgRespErrorNotify(error);
          return false;
        }).finally(()=>{
          if (connectionStatusChecks.get(item) === check) {
            connectionStatusChecks.delete(item);
          }
        });
      connectionStatusChecks.set(item, check);
    };
    let disconnect_from_server = async function(obj, data, tree, item, notify=false) {
      let d = data,
        i = item,
        t = tree,
        label = data.label;

      let disconnect = function() {
        t.setLabel(i, {label: `[Disconnecting...] ${label}`, className: 'text-muted'});
        t.close(i);
        getApiInstance().delete(
          obj.generate_url(i, 'connect', d, true),
        ).then(({data: res})=> {
          if (res.success == 1) {
            if (notify) {
              pgAdmin.Browser.notifier.success(res.info);
            } else {
              pgAdmin.Browser.notifier.success(`${label} - ${res.info}`);
            }
            d = t.itemData(i);
            t.removeIcon(i);
            d.connected = false;
            removeSQLConnections(d._id);
            if (d.cde_endpoint) {
              d.runtime_verification_state = 'unverified';
              d.cde_session_authenticated = false;
            }
            d.label = label;
            t.setLabel(i, {label});
            // Update server tree node data after server diconnected.
            t.update(i,d);
            // Generate the event that server is disconnected
            pgBrowser.Events.trigger(
              'pgadmin:server:disconnect',
              {item: i, data: d}, false
            );
            if (d.shared && pgAdmin.server_mode == 'True'){
              d.icon = 'icon-shared-server-not-connected';
            }else{
              d.icon = 'icon-server-not-connected';
            }
            t.addIcon(i, {icon: d.icon});
            obj.callbacks.refresh.apply(obj, [null, i]);
            setTimeout(() => {
              t.close(i);
            }, 10);
            if (pgBrowser.serverInfo && d._id in pgBrowser.serverInfo) {
              delete pgBrowser.serverInfo[d._id];
            }
          } else {
            pgAdmin.Browser.notifier.errorText(res.errormsg);
            t.setLabel(i, {label});
            t.unload(i);
          }
        }).catch(function(error) {
          pgAdmin.Browser.notifier.pgRespErrorNotify(error);
          t.setLabel(i, {label});
          t.unload(i);
        });
      };

      if (notify) {
        pgAdmin.Browser.notifier.confirm(
          gettext('Disconnect from server'),
          gettext('Are you sure you want to disconnect from the server <b>%s</b>?', label),
          function() { disconnect(); },
          function() { return true;},
          gettext('Disconnect'),
          gettext('Cancel'),
          'disconnect'
        );
      } else {
        disconnect();
      }
    };
  }

  if (!pgBrowser.Nodes['cde_resource']) {
    pgBrowser.Nodes['cde_resource'] = pgBrowser.Node.extend({
      parent_type: ['cde_resource_group', 'cde_database_target'],
      type: 'cde_resource',
      label: gettext('Provider resource'),
      callbacks: {
        activated: function(item, data) {
          return openProviderObject(data, item);
        },
      },
      hasProperties: false,
      hasSQL: false,
      hasStatistics: false,
      hasDependencies: false,
      hasDependents: false,
      can_expand: function(data) {
        return data?.expandable === true;
      },
      Init: function() {
        this.initialized = true;
      },
    });
  }

  if (!pgBrowser.Nodes['cde_resource_group']) {
    pgBrowser.Nodes['cde_resource_group'] = pgBrowser.Node.extend({
      parent_type: [
        'server', 'cde_database_target', 'cde_resource',
      ],
      type: 'cde_resource_group',
      label: gettext('Provider object group'),
      hasProperties: false,
      hasSQL: false,
      hasStatistics: false,
      hasDependencies: false,
      hasDependents: false,
      can_expand: true,
      Init: function() {
        this.initialized = true;
      },
    });
  }

  if (!pgBrowser.Nodes['cde_database_target']) {
    pgBrowser.Nodes['cde_database_target'] = pgBrowser.Node.extend({
      parent_type: 'server',
      type: 'cde_database_target',
      label: gettext('Provider database'),
      hasProperties: true,
      hasSQL: false,
      hasStatistics: true,
      hasCollectiveStatistics: true,
      hasDependencies: false,
      hasDependents: false,
      can_expand: true,
      callbacks: {
        beforeopen: function(item) {
          return beforeOpenProviderDatabase(
            pgBrowser.tree, pgBrowser.Nodes.server, item
          );
        },
      },
      Init: function() {
        this.initialized = true;
      },
    });
  }

  return pgBrowser.Nodes['server'];
});
