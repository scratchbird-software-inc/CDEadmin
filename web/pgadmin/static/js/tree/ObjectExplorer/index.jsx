/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import React, { useEffect, useMemo, useRef, useState } from 'react';
import {Tree} from '../tree';
import * as pgadminUtils from '../../utils';

import { Directory, FileType } from 'react-aspen';
import { ManageTreeNodes } from '../tree_nodes';
import {
  Tree as CDETree,
  TreeModel as CDETreeModel,
} from 'sources/cdeadmin_ui/navigation/Tree';
import ContextMenu from 'sources/cdeadmin_ui/navigation/ContextMenu';
import {compareFirebirdNodes} from 'sources/cdeadmin_ui/navigation/firebirdTreeOrder';
import {
  descriptorFromTreeMetadata,
} from 'sources/cdeadmin_ui/navigation/TreeNode';
import {
  treeActionRegistry,
} from 'sources/cdeadmin_ui/navigation/TreeActions';
import { generateNodeUrl } from '../../../../browser/static/js/node_ajax';
import { copyToClipboard } from '../../clipboard';
import { usePgAdmin } from '../../PgAdminProvider';
import ObjectExplorerFilter from './ObjectExplorerFilter';
import usePreferences from '../../../../preferences/static/js/store';
import gettext from 'sources/gettext';
import getApiInstance from '../../api_instance';
import {descriptorClient} from 'sources/cdeadmin_ui/objects/DescriptorClient';
import {
  isProviderContextNode,
  providerTreeContextActions,
} from 'pgbrowser/ProviderContextMenu';
import {setTreeKeyProvider} from 'sources/cdeadmin_ui/commands/treeKeyProvider';

function postTreeReady(b) {
  const draggableTypes = [
    'collation domain domain_constraints fts_configuration fts_dictionary fts_parser fts_template synonym table partition type sequence package view mview foreign_table edbvar',
    'schema column database cast event_trigger extension language foreign_data_wrapper foreign_server user_mapping compound_trigger index index_constraint primary_key unique_constraint check_constraint exclusion_constraint foreign_key rule publication subscription',
    'trigger trigger_function',
    'edbfunc function edbproc procedure',
    'coll-column'
  ];
  const getQualifiedName = (data, item)=>{
    if(draggableTypes[0].includes(data._type)) {
      return pgadminUtils.fully_qualify(b, data, item);
    } else if(draggableTypes[1].includes(data._type)) {
      return pgadminUtils.quote_ident(data._label);
    } else if(draggableTypes[3].includes(data._type)) {
      let newData = {...data};
      let parsedFunc = pgadminUtils.parseFuncParams(newData._label);
      newData._label = parsedFunc.func_name;
      return pgadminUtils.fully_qualify(b, newData, item);
    } else {
      return data._label;
    }
  };

  b.tree.registerDraggableType({
    [draggableTypes[0]] : (data, item, treeNodeInfo)=>{
      let text = getQualifiedName(data, item);
      return {
        text: text,
        objUrl: generateNodeUrl.call(b.Nodes[data._type], treeNodeInfo, 'properties', data, true),
        nodeType: data._type,
        cur: {
          from: text.length,
          to: text.length,
        },
      };
    },
    [draggableTypes[1]] : (data)=>{
      return getQualifiedName(data);
    },
    [draggableTypes[2]] : (data)=>{
      return getQualifiedName(data);
    },
    [draggableTypes[3]] : (data, item)=>{
      let parsedFunc = pgadminUtils.parseFuncParams(data._label),
        dropVal = getQualifiedName(data, item),
        curPos = {from: 0, to: 0};

      if(parsedFunc.params.length > 0) {
        dropVal = dropVal + '(';
        curPos.from =  dropVal.length;
        dropVal = dropVal + parsedFunc.params[0][0];
        curPos.to = dropVal.length;

        for(let i=1; i<parsedFunc.params.length; i++) {
          dropVal = dropVal + ', ' + parsedFunc.params[i][0];
        }

        dropVal = dropVal + ')';
      } else {
        dropVal = dropVal + '()';
        curPos.from = curPos.to = dropVal.length;
      }

      return {
        text: dropVal,
        cur: curPos,
      };
    },
    [draggableTypes[4]] : (_data, item)=>{
      return item?.children?.map((ci)=>{
        return getQualifiedName(ci._metadata.data);
      }).join(', ') ?? '';
    }
  });

  b.tree.onNodeCopy((data, item)=>{
    copyToClipboard(getQualifiedName(data, item));
  });
}

export function resolveExplorerDescriptorVersion(itemData, hierarchy) {
  return (
    itemData?.verified_runtime_version ||
    itemData?.cde_engine_version ||
    hierarchy?.server?.verified_runtime_version ||
    hierarchy?.server?.cde_engine_version ||
    undefined
  );
}

export function isCredentialRequiredError(error) {
  const status = error?.response?.status ?? error?.status;
  const code = error?.response?.data?.data?.code ?? error?.data?.code ?? error?.code;
  const message = String(
    error?.response?.data?.errormsg || error?.message || ''
  );
  return (
    code === 'CREDENTIAL_REQUIRED' ||
    (status === 401 && /credential|verify|password|session/i.test(message))
  );
}

function findServerItemForPath(root, targetPath) {
  if (!root || !targetPath) return {serverItem: null, databaseTargetId: undefined};
  const queue = [...(root.children || [])];
  let serverItem = null;
  let databaseTargetId;
  while (queue.length > 0) {
    const entry = queue.shift();
    if (!entry?.path || !targetPath.startsWith(entry.path)) continue;
    const data = entry._metadata?.data;
    if (data?._type === 'server') {
      serverItem = entry;
    } else if (data?._type === 'cde_database_target') {
      databaseTargetId = data._id || data.cde_database_target_id;
    }
    if (Array.isArray(entry.children)) {
      queue.push(...entry.children);
    }
  }
  return {serverItem, databaseTargetId};
}

export default function ObjectExplorer() {
  const [contextPos, setContextPos] = React.useState(null);
  const [contextNode, setContextNode] = React.useState(null);
  const [contextItem, setContextItem] = React.useState(null);
  const [, setLocaleRev] = useState(0);

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const onLang = (ev) => setLocaleRev((prev) => ev?.detail?.revision ?? prev + 1);
    window.addEventListener('scratchrobin:language-changed', onLang);
    return () => window.removeEventListener('scratchrobin:language-changed', onLang);
  }, []);
  const pgAdmin = usePgAdmin();
  const engineTypePrefs = usePreferences().getPreferencesForModule('NODE-engine_type');
  const contextMenuItems = pgAdmin.Browser.BrowserContextMenu;
  const [treeModelLoaded, setTreeModelLoaded] = useState(false);
  const treeModelXRef = useRef();
  const treeHandleRef = useRef(null);
  const MOUNT_POINT = '/browser';
  const mtree = useMemo(()=>new ManageTreeNodes(), []);

  const stampChildResolvedPaths = React.useCallback((parentDir) => {
    if (!parentDir?.path || !Array.isArray(parentDir.children)) return;
    for (const child of parentDir.children) {
      const childData = child?._metadata?.data;
      if (childData?.id) {
        child.resolvedPathCache = `${parentDir.path}/${childData.id}`;
        pgAdmin.Browser?.tree?.addNewNode?.(childData.id, childData, child, parentDir.path);
      }
    }
  }, [pgAdmin]);

  const expandRootServerGroups = React.useCallback(async (handle = treeHandleRef.current) => {
    const root = treeModelXRef.current?.root;
    if (!root || typeof handle?.openDirectory !== 'function') return;
    try {
      root.isExpanded = true;
      await root.ensureLoaded();
      stampChildResolvedPaths(root);
      const children = Array.isArray(root.children) ? [...root.children] : [];
      for (const group of children) {
        if (group && group.type === FileType.Directory) {
          if (!group.isExpanded) {
            if (Array.isArray(group._children) && group._children.length === 0) {
              group._children = null;
            }
            await handle.openDirectory(group);
          }
          stampChildResolvedPaths(group);
          if (Array.isArray(group.children) && group.children.length === 0) {
            await handle.closeDirectory?.(group);
          }
        }
      }
    } catch {
      // Ignore transient load/expand race during unmount or refresh.
    }
  }, [stampChildResolvedPaths]);

  const showEmptyEnginesBanner = useMemo(() => {
    if (!engineTypePrefs || typeof engineTypePrefs !== 'object') return false;
    const keys = Object.keys(engineTypePrefs).filter((k) => k.startsWith('show_connector_'));
    if (keys.length === 0) return false;
    return !keys.some((k) => Boolean(engineTypePrefs[k]));
  }, [engineTypePrefs]);

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const handleConnectorsChanged = async () => {
      try {
        await usePreferences.getState?.()?.cache?.();
      } catch {
        // Ignore offline/test cache errors.
      }
      const root = treeModelXRef.current?.root;
      const handle = treeHandleRef.current;
      if (!root) return;
      root.isExpanded = true;
      await root.ensureLoaded();
      if (!Array.isArray(root.children) || root.children.length === 0) {
        if (mtree?.tempTree) {
          mtree.tempTree.children = [];
        }
        if (root.hardReloadChildren) {
          await root.hardReloadChildren();
        }
      }
      stampChildResolvedPaths(root);
      const groups = Array.isArray(root.children) ? [...root.children] : [];
      for (const group of groups) {
        if (!group || group.type !== FileType.Directory) continue;
        const previouslyExpandedEngines = new Set(
          (Array.isArray(group.children) ? group.children : [])
            .filter((c) => c?.isExpanded && c?._metadata?.data?.id)
            .map((c) => c._metadata.data.id)
        );
        const mGroup = mtree?.findNode?.(group.path);
        if (mGroup) {
          mGroup.children = [];
        }
        if (group._metadata?.data) {
          group._metadata.data.has_children = true;
        }
        if (handle) {
          if (group.isExpanded) {
            await handle.closeDirectory(group);
          }
          group._children = null;
          await handle.openDirectory(group);
          stampChildResolvedPaths(group);
          if (Array.isArray(group.children) && group.children.length === 0) {
            await handle.closeDirectory(group);
          } else if (previouslyExpandedEngines.size > 0 && Array.isArray(group.children)) {
            for (const conn of group.children) {
              if (previouslyExpandedEngines.has(conn?._metadata?.data?.id)) {
                await handle.openDirectory(conn);
                stampChildResolvedPaths(conn);
              }
            }
          }
        } else if (group.hardReloadChildren) {
          await group.hardReloadChildren();
          stampChildResolvedPaths(group);
        }
      }
      setLocaleRev((prev) => prev + 1);
      handle?.resize?.();
    };
    window.addEventListener('scratchrobin:connectors-changed', handleConnectorsChanged);
    const deregisterRefresh = pgAdmin?.Browser?.Events?.on?.(
      'pgadmin-browser:tree:refresh',
      handleConnectorsChanged
    );
    return () => {
      window.removeEventListener('scratchrobin:connectors-changed', handleConnectorsChanged);
      if (typeof deregisterRefresh === 'function') {
        deregisterRefresh();
      } else {
        pgAdmin?.Browser?.Events?.off?.('pgadmin-browser:tree:refresh', handleConnectorsChanged);
      }
    };
  }, [expandRootServerGroups, mtree, pgAdmin, stampChildResolvedPaths]);

  useEffect(()=>{
    // Init Tree with the Tree Parent node '/browser'
    mtree.init(MOUNT_POINT);

    const host = {
      pathStyle: 'unix',
      getItems: async (path) => {
        try {
          return await mtree.readNode(path);
        } catch (err) {
          if (isCredentialRequiredError(err)) {
            const {serverItem, databaseTargetId} = findServerItemForPath(
              treeModelXRef.current?.root,
              path
            );
            const serverNode = pgAdmin?.Browser?.Nodes?.server;
            if (serverItem && serverNode?.callbacks?.verify_cde_endpoint) {
              serverNode.callbacks.verify_cde_endpoint.call(serverNode, {
                item: serverItem,
                databaseTargetId,
                openOnSuccess: true,
                openOnSuccessItem: pgAdmin?.Browser?.tree?.selected?.() || serverItem,
              });
            }
          }
          throw err;
        }
      },
      sortComparator: (a, b) => {
        const firebirdOrder = compareFirebirdNodes(a, b);
        if (firebirdOrder !== null) return firebirdOrder;
        // Favourite connections list first (DM-CONN-08); the name order follows.
        const favourite = (node) => node?._metadata?.data?.cde_favourite === true;
        if (favourite(a) !== favourite(b)) return favourite(a) ? -1 : 1;
        // No need to sort columns
        if (a._metadata && a._metadata.data._type == 'column') return 0;
        // Sort alphabetically
        if (a.constructor === b.constructor) {
          return pgAdmin.natural_sort(a.fileName, b.fileName);
        }
        let retval = 0;
        if (a.constructor === Directory) {
          retval = -1;
        } else if (b.constructor === Directory) {
          retval = 1;
        }
        return retval;
      },
    };

    treeModelXRef.current = new CDETreeModel(host, MOUNT_POINT);

    treeModelXRef.current.root.ensureLoaded().then(()=>{
      setTreeModelLoaded(true);
    });
  }, []);

  const itemHandle = function onReady(handler) {
    treeHandleRef.current = handler;
    pgAdmin.Browser.tree = new Tree(handler, mtree, pgAdmin.Browser);
    postTreeReady(pgAdmin.Browser);
    void expandRootServerGroups(handler);
  };
  // Create Node
  const create = async (parentPath, _data) => {
    try {
      const _node_path = parentPath + '/' + _data.id;
      return mtree.addNode(parentPath, _node_path, _data);
    } catch {
      return null; // or throw error as you see fit
    }
  };

  // Remove Node
  const remove = async (path, _removeOnlyChild) => {
    try {
      await mtree.removeNode(path, _removeOnlyChild);
      return true;
    } catch {
      return false; // or throw error as you see fit
    }
  };

  // Update Node
  const update = async (path, data) => {
    try {
      await mtree.updateNode(path, data);
      return true;
    } catch {
      return false; // or throw error as you see fit
    }
  };

  useEffect(() => {
    const events = pgAdmin?.Browser?.Events;
    if (!events?.on) return undefined;
    const onSelected = (item, rawData) => {
      if (!item) return;
      const itemData = rawData || item._metadata?.data || {};
      const hierarchy = pgAdmin.Browser?.tree?.getTreeNodeHierarchy?.(item) ?? {};
      const engine = itemData.cde_engine_id || hierarchy?.server?.cde_engine_id;
      const version = resolveExplorerDescriptorVersion(itemData, hierarchy);
      if (engine) {
        const client = descriptorClient(getApiInstance());
        if (!client.cached(engine, {version})) {
          client.bundle(engine, {version})
            .then(() => setLocaleRev((n) => n + 1))
            .catch(() => {});
        }
      }
      if (
        (itemData._type === 'cde_resource_group' || Boolean(itemData.inode)) &&
        itemData.has_children !== false &&
        (!Array.isArray(item.children) || item.children.length === 0)
      ) {
        const loader =
          typeof treeHandleRef.current?.openDirectory === 'function'
            ? treeHandleRef.current.openDirectory(item)
            : typeof item.ensureLoaded === 'function'
              ? item.ensureLoaded()
              : null;
        if (loader?.then) {
          loader
            .then(() => {
              pgAdmin.Browser?.Events?.trigger?.('pgadmin-browser:tree:updated', item, itemData);
            })
            .catch(() => {});
        }
      }
    };
    events.on('pgadmin-browser:tree:selected', onSelected);
    return () => events.off?.('pgadmin-browser:tree:selected', onSelected);
  }, [pgAdmin]);

  const onContextMenu = React.useCallback(async (ev, item)=>{
    ev.preventDefault();
    if(item) {
      await pgAdmin.Browser.tree.select(item);
      const itemData = item._metadata?.data ?? {};
      const hierarchy = pgAdmin.Browser.tree.getTreeNodeHierarchy?.(item) ?? {};
      const engine = itemData.cde_engine_id || hierarchy?.server?.cde_engine_id;
      const version = resolveExplorerDescriptorVersion(itemData, hierarchy);
      if (engine) {
        const client = descriptorClient(getApiInstance());
        if (!client.cached(engine, {version})) {
          client.bundle(engine, {version})
            .then(() => setLocaleRev((n) => n + 1))
            .catch(() => {});
        }
      }
      setContextNode(descriptorFromTreeMetadata(
        itemData, item.children?.length ?? 0
      ));
      setContextItem(item);
      setContextPos({x: ev.clientX, y: ev.clientY});
    }
  }, []);

  // The keyboard dispatcher (G-2) asks the tree what is selected and which actions that node declares.
  React.useEffect(() => setTreeKeyProvider({
    selected: () => {
      const tree = pgAdmin.Browser.tree;
      const item = tree?.selected?.();
      return item ? {item, itemData: tree.itemData(item)} : null;
    },
    actions: (itemData, item) => providerTreeContextActions(itemData, item) ?? [],
    refresh: (item) => pgAdmin.Browser.tree.refresh(item),
    openActionsMenu: (item) => {
      const row = document.querySelector('[role="treeitem"][aria-selected="true"]');
      const box = row?.getBoundingClientRect();
      onContextMenu({
        preventDefault: () => {}, clientX: box ? box.left + 24 : 24, clientY: box ? box.bottom : 24,
      }, item);
    },
  }), [onContextMenu]);

  if(!treeModelLoaded) {
    return <span>Loading...</span>;
  }

  const contextMetadata = contextItem?._metadata?.data ?? {};
  const providerMenuItems = contextNode ? (
    isProviderContextNode(contextMetadata) ?
      providerTreeContextActions(contextMetadata, contextItem) :
      treeActionRegistry.resolve({
        node: contextNode,
        item: contextItem,
        tree: pgAdmin.Browser.tree,
      }, contextMenuItems)
  ) : [];

  return (
    <div style={{height: '100%', display: 'flex', flexDirection: 'column'}}>
      {showEmptyEnginesBanner && (
        <div
          data-cdeadmin-qa-key="object-explorer-empty-engines-banner"
          style={{
            margin: '4px 6px',
            padding: '8px 10px',
            borderRadius: 8,
            border: '1px solid var(--sr-accent, #28749e)',
            background: 'var(--sr-accent-subtle, rgba(40,116,158,0.10))',
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
            fontSize: '0.78rem',
          }}
        >
          <div style={{fontWeight: 600}}>
            {gettext('No database engines are enabled yet.')}
          </div>
          <button
            type="button"
            data-cdeadmin-qa-key="object-explorer-enable-engines"
            onClick={() => {
              if (typeof window !== 'undefined') {
                window.dispatchEvent(
                  new CustomEvent('scratchrobin:open-preferences', {
                    detail: {mode: 'global', sectionId: 'engines:connectors'},
                  })
                );
              }
            }}
            style={{
              alignSelf: 'flex-start',
              padding: '4px 10px',
              borderRadius: 6,
              border: '1px solid var(--sr-accent, #28749e)',
              background: 'var(--sr-accent, #28749e)',
              color: '#ffffff',
              fontWeight: 600,
              fontSize: '0.76rem',
              cursor: 'pointer',
            }}
          >
            {gettext('Enable Database Engines…')}
          </button>
        </div>
      )}
      <div style={{flex: 1, minHeight: 0}}>
        <CDETree
          ariaLabel={gettext('Database object explorer')}
          model={treeModelXRef.current}
          onReady={itemHandle}
          create={create} update={update} remove={remove}
          height={'100%'} disableCache={true} onContextMenu={onContextMenu}
          onScroll={()=>{
            contextPos && setContextPos(null);
          }}
        />
      </div>
      <ObjectExplorerFilter />
      <ContextMenu position={contextPos} onClose={()=>{
        setContextPos(null);
        setContextNode(null);
        setContextItem(null);
      }} menuItems={providerMenuItems} label="Object Context Menu" />
    </div>
  );
}
