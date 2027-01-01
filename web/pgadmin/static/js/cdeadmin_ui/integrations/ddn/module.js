/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import React from 'react';
import {ProjectAssetClient} from '../../projects/ProjectAssetClient';
import {DDNDesignerSurface} from './DDNDesignerSurface';
import {DDNViewerSurface} from './DDNViewerSurface';
import {splitDDNAssetContent} from './contracts';
import {DiagramsNavigator, requestDiagramCreate} from './DiagramsNavigator';

export const DDN_MODULE_ID = 'cdeadmin.ddn';
export const PROJECT_ASSET_SERVICE_ID = 'project.assets';

function surfaceActionCommand(id, label, description, iconKey) {
  return {
    // Needs the open SBN surface's invoke (owner direction 2026-11-08: not on
    // the Tools menu).
    id, label, description, iconKey, surfaces: ['toolbar'],
    macroCallable: false,
    enabledWhen: (context) => context.enabled !== false,
    execute: (_args, context) => {
      if(typeof context.invoke !== 'function') {
        throw new Error(`Command ${id} requires an active SBN surface.`);
      }
      return context.invoke();
    },
  };
}

function surfaceCommandExecutor(context) {
  return (id, commandContext) => {
    if(!context.commands?.execute) {
      throw new Error('Workbench command authority is unavailable.');
    }
    return context.commands.execute(id, {}, commandContext);
  };
}

function assetArguments(args) {
  return args && typeof args.projectId === 'string' &&
    typeof args.assetId === 'string' ? true :
    'A projectId and assetId are required.';
}

function openCommand(surfaceId) {
  return async (args, context) => {
    if(typeof context.openSurface !== 'function') {
      throw new Error('Workbench surface opening authority is unavailable.');
    }
    return context.openSurface(surfaceId, {
      toolInstanceId: args.toolInstanceId ??
        `${surfaceId}:${args.projectId}:${args.assetId}`,
      restoreRef: args.assetId,
      projectId: args.projectId,
      title: args.title,
    });
  };
}

async function loadBoundAsset(descriptor, context) {
  const client = context.services?.[PROJECT_ASSET_SERVICE_ID] ??
    context.projectAssetClient;
  if(!client) throw new Error('Project asset service is unavailable.');
  const asset = await client.asset(descriptor.projectId, descriptor.restoreRef);
  if(asset?.asset_type !== 'ddn-workspace') {
    throw new Error('The requested project asset is not an SBN workspace.');
  }
  return {client, asset, ...splitDDNAssetContent(asset.content)};
}

export function ddnModuleDefinition() {
  return {
    id: DDN_MODULE_ID,
    version: '1.0.0',
    title: 'SBN diagrams',
    iconKey: 'tool.erd',
    serviceRequirements: [PROJECT_ASSET_SERVICE_ID],
    contributions: {
      surfaces: [
        {
          id: 'diagram.ddn.viewer', title: 'SBN Viewer',
          iconKey: 'tool.erd', assetTypes: ['ddn-workspace'],
          readOnly: true, editable: false, detachable: true,
          duplicable: true, fullscreen: true, presentation: true,
          restore: async (descriptor, context) => {
            const {snapshot} = await loadBoundAsset(descriptor, context);
            return React.createElement(DDNViewerSurface, {
              snapshot,
              presentation: context.presentation === true,
              executeCommand: surfaceCommandExecutor(context),
              onExport: context.onExport,
              onError: context.onError,
            });
          },
        },
        {
          id: 'diagram.ddn.designer', title: 'SBN Designer',
          iconKey: 'tool.erd', assetTypes: ['ddn-workspace'],
          readOnly: true, editable: true, detachable: true,
          duplicable: false, fullscreen: true,
          restore: async (descriptor, context) => {
            const {client, asset, snapshot, attachments} = await loadBoundAsset(descriptor, context);
            return React.createElement(DDNDesignerSurface, {
              snapshot,
              assetRef: asset.assetRef,
              readOnly: asset.access === 'viewer' || !asset.editor_capable,
              saveAsset: (payload) => client.saveDDNAsset({...payload, ...(asset.metadata?{metadata:asset.metadata}:{}), snapshot: {...payload.snapshot,...attachments}}),
              executeCommand: surfaceCommandExecutor(context),
              onStateChange: (state) => context.setSurfaceState?.({
                dirty: state.persistence !== 'clean',
                persistence: state.persistence,
                sourceRevision: state.revision,
              }),
              onReady: (controller) => context.setSurfaceState?.({
                ddnBeforeClose: () => controller.beforeClose(),
              }),
              onExport: context.onExport,
              onError: context.onError,
            });
          },
          canClose: async (_descriptor, context) => {
            try {
              return (context.ddnBeforeClose ? await context.ddnBeforeClose() : context.dirty) ? {
                allowed: false, reason: 'Save or discard the SBN changes first.',
              } : {allowed: true, reason: ''};
            } catch(error) { return {allowed: false, reason: error.message}; }
          },
        },
      ],
      commands: [
        // The open commands need a project asset, which a bare menu click cannot
        // supply (owner direction 2026-11-08). Owner direction 2026-11-08 (later):
        // the proof-of-concept SBN viewer and designer stay off the menus; the
        // task-specific designers are used instead. The commands remain callable
        // from the Project Explorer and other code, so only their surface changes.
        {
          id: 'ddn.viewer.open', label: 'Open in SBN Viewer',
          description: 'Open the selected SBN project asset read-only.',
          iconKey: 'tool.erd', surfaces: ['toolbar'],
          validateArguments: assetArguments,
          execute: openCommand('diagram.ddn.viewer'),
        },
        {
          id: 'ddn.designer.open', label: 'Open in SBN Designer',
          description: 'Edit the selected SBN project asset.',
          iconKey: 'tool.erd', surfaces: ['toolbar'],
          permission: ['project.asset.edit'],
          validateArguments: assetArguments,
          execute: openCommand('diagram.ddn.designer'),
        },
        {
          id: 'ddn.diagrams.new', label: 'New Diagram…',
          description: 'Create a named diagram (crow\'s foot ERD by default) as a project asset.',
          iconKey: 'tool.erd', surfaces: ['tools', 'project'],
          permission: ['project.asset.edit'],
          execute: (_args, context) => {
            context.showActivity?.('activity.diagrams');
            requestDiagramCreate();
          },
        },
        {
          id: 'ddn.diagrams.show', label: 'Diagrams',
          description: 'List the diagrams in your projects.',
          iconKey: 'tool.erd', surfaces: ['tools', 'view'],
          execute: (_args, context) => {
            if(typeof context.showActivity !== 'function') {
              throw new Error('Workbench activity authority is unavailable.');
            }
            return context.showActivity('activity.diagrams');
          },
        },
        surfaceActionCommand('ddn.viewer.fit', 'Fit SBN View',
          'Fit the active SBN view to its content.', 'action.fit'),
        surfaceActionCommand('ddn.viewer.export', 'Export SBN View',
          'Export the active SBN view through the SBN public API.', 'action.export'),
        surfaceActionCommand('ddn.designer.save', 'Save SBN Workspace',
          'Save the active SBN workspace as a versioned project asset.', 'action.save'),
        surfaceActionCommand('ddn.designer.undo', 'Undo SBN Change',
          'Undo the last SBN Designer source change.', 'action.undo'),
        surfaceActionCommand('ddn.designer.redo', 'Redo SBN Change',
          'Redo the last undone SBN Designer source change.', 'action.redo'),
        surfaceActionCommand('ddn.designer.create', 'Create SBN Definition',
          'Create a definition through the SBN Designer session API.', 'action.new'),
        surfaceActionCommand('ddn.designer.export', 'Export SBN Design',
          'Export the active SBN design through the SBN public API.', 'action.export'),
      ],
      activity: [{
        id: 'activity.diagrams', label: 'Diagrams', iconKey: 'tool.erd',
        priority: 50, surfaceId: 'diagram.ddn.viewer',
        render: () => React.createElement(DiagramsNavigator),
      }],
      inspector: [{
        id: 'inspector.ddn.validation', label: 'SBN validation',
        priority: 70, when: (context) => context.surfaceId?.startsWith('diagram.ddn.'),
        render: (context) => context.validation ?? [],
      }],
      status: [{
        id: 'status.ddn.persistence', label: 'SBN save state', priority: 40,
        when: (context) => context.surfaceId?.startsWith('diagram.ddn.'),
        value: (context) => context.persistence ?? 'clean',
      }],
    },
  };
}

export function registerDDNModule({modules, services, api}={}) {
  if(!modules || !services) {
    throw new TypeError('SBN registration requires module and service registries.');
  }
  const removeService = services.has(PROJECT_ASSET_SERVICE_ID) ? null :
    services.register({
      id: PROJECT_ASSET_SERVICE_ID,
      version: '1.0.0',
      factory: () => new ProjectAssetClient(api),
    });
  const removeModule = modules.register(ddnModuleDefinition());
  return () => {
    removeModule();
    removeService?.();
  };
}
