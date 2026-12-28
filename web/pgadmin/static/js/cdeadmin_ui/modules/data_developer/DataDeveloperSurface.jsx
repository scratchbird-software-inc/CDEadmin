/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Data Developer work area (docs/DATA_DEVELOPER.md section 4, docs/UI_PATTERNS.md UI-D1): Home is the first tab and is always there; Test data and Masked copy (the surfaces that work) are
// tabs; a surface that is not built opens its status page (what it will do, what exists, what it waits on). The Streams board is the left drawer, the limits of the selected engine the right
// drawer, and the icon bar and menus are registered here. The existing frameworks (Schema Compare, Pipelines, Change capture, Replication, Migration) are offered by name from their status
// page; those with no engine adapter are labelled as not connected.

import {useEffect, useMemo, useRef} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {Button} from '../../primitives/Button';
import {useSQLConnections} from '../../editors/SQLConnections';
import {useProjectInstanceScope, useProjectShell} from '../../shell/ProjectShell';
import StatusPage from '../../shell/home/StatusPage';
import {HOME_CUSTOMISE_EVENT} from '../../shell/home/HomePage';
import {useMemberTiles} from '../../shell/home/useMemberTiles';
import MaskedCopyWorkspace from './MaskedCopyWorkspace';
import TestDataLauncher from './TestDataLauncher';
import DataDeveloperHome from './DataDeveloperHome';
import {MaskedCopyClient} from './maskedCopyClient';
import SourceControlPanel from './SourceControlPanel';
import {SourceControlClient} from './sourceControlClient';
import {MoveDataClient} from './moveDataClient';
import MoveDataPanel from './MoveDataPanel';
import PipelinesPanel from './PipelinesPanel';
import {PipelineClient} from './pipelineClient';
import ChangeCapturePanel from './ChangeCapturePanel';
import {CaptureClient} from './captureClient';
import ReplicationPanel from './ReplicationPanel';
import {ReplicationClient} from './replicationClient';
import {developerSelection, useDeveloperSelection} from './developerSelection';
import {statusPage} from './statusPages';
import {buildDataDeveloperMenus, buildDataDeveloperTiB} from './dataDeveloperTib';

function StatusSurface({id}) {
  const page = statusPage(id);
  const members = useMemberTiles('data-developer');
  const member = page?.member ? members.find((m) => m.id === `member-${page.member}`) : null;
  const actions = member ? <Button aria-label={`${gettext('Open')} ${member.label}`} onClick={() => member.onClick()}>{page.connected ? `${gettext('Open')} ${member.label}` : `${gettext('Open the')} ${member.label} ${gettext('framework (not connected to an engine yet)')}`}</Button> : null;
  return <StatusPage surface={page} testId={`status-${id}`} onHome={() => developerSelection.home()} actions={actions} />;
}
StatusSurface.propTypes = {id: PropTypes.string};

export default function DataDeveloperSurface({client, sourceClient, moveClient, pipelineClient, captureClient, replicationClient}) {
  const selection = useDeveloperSelection();
  const copyClient = useMemo(() => client || new MaskedCopyClient(), [client]);
  const gitClient = useMemo(() => sourceClient || new SourceControlClient(), [sourceClient]);
  const importClient = useMemo(() => moveClient || new MoveDataClient(), [moveClient]);
  const replClient = useMemo(() => replicationClient || new ReplicationClient(), [replicationClient]);
  const cdcClient = useMemo(() => captureClient || new CaptureClient(), [captureClient]);
  const etlClient = useMemo(() => pipelineClient || new PipelineClient(), [pipelineClient]);
  const {entries} = useSQLConnections();
  const shell = useProjectShell();
  const shellRef = useRef(shell);
  shellRef.current = shell;
  const instId = useProjectInstanceScope()?.instanceId || '';
  const handlers = {
    home: () => developerSelection.home(), testData: () => developerSelection.show('testdata'), maskedCopy: () => developerSelection.show('copy'), refresh: () => developerSelection.changed(),
    customise: () => { developerSelection.home(); setTimeout(() => window.dispatchEvent(new CustomEvent(HOME_CUSTOMISE_EVENT, {detail: {moduleId: 'data-developer'}})), 0); },
    toggleLeftDrawer: () => shellRef.current?.toggleLeftDrawer?.(), toggleRightDrawer: () => shellRef.current?.actionsRegistry?.execute?.('shell.right_drawer.toggle'),
  };
  const handlersRef = useRef(handlers);
  handlersRef.current = handlers;
  useEffect(() => {
    const current = shellRef.current;
    if (!current?.updateInstance || !instId) return;
    const proxy = Object.fromEntries(Object.keys(handlersRef.current).map((name) => [name, (...args) => handlersRef.current[name](...args)]));
    const {actions, ribbonTabs} = buildDataDeveloperTiB({pfx: `data-developer.${instId}`, state: {tab: selection.tab}, handlers: proxy});
    const page = selection.tab === 'status' ? statusPage(selection.status) : null;
    current.updateInstance(instId, {actions, ribbonTabs, menus: buildDataDeveloperMenus(`data-developer.${instId}`), ribbonMode: 'ms-grouped', useUnderTabs: true,
      renderStatus: () => <span aria-label={gettext('Status')}>{`${gettext('Data Developer')} · ${selection.tab === 'home' ? gettext('Home') : selection.tab === 'testdata' ? gettext('Test data') : selection.tab === 'copy' ? gettext('Masked copy') : page?.label || ''}`}</span>});
  }, [instId, selection.tab, selection.status]);

  const tabs = [['home', gettext('Home')], ['testdata', gettext('Test data')], ['copy', gettext('Masked copy')],
    ...(selection.tab === 'status' && statusPage(selection.status) ? [['status', statusPage(selection.status).label]] : [])];
  return (
    <Box data-testid="data-developer-surface" sx={{display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0}}>
      <Box role="tablist" aria-label={gettext('Data Developer')} sx={{display: 'flex', gap: '6px', padding: '6px 8px', borderBottom: '1px solid', borderColor: 'divider'}}>
        {tabs.map(([id, label]) => (
          <Button key={id} role="tab" aria-selected={selection.tab === id} intent={selection.tab === id ? 'primary' : 'neutral'}
            onClick={() => (id === 'home' ? developerSelection.home() : id === 'status' ? developerSelection.set({tab: 'status'}) : developerSelection.show(id))}>{label}</Button>))}
      </Box>
      <Box sx={{flex: 1, minHeight: 0, overflow: 'auto'}}>
        {selection.tab === 'home' ? <DataDeveloperHome client={copyClient} connections={entries} refreshKey={selection.changes} /> : null}
        {selection.tab === 'testdata' ? <TestDataLauncher client={copyClient} connections={entries} /> : null}
        {selection.tab === 'copy' ? <MaskedCopyWorkspace client={copyClient} connections={entries} /> : null}
        {selection.tab === 'status' && selection.status === 'source' ? <SourceControlPanel client={gitClient} connections={entries} /> : null}
        {selection.tab === 'status' && selection.status === 'move' ? <MoveDataPanel client={importClient} connections={entries} /> : null}
        {selection.tab === 'status' && selection.status === 'pipelines' ? <PipelinesPanel client={etlClient} moveClient={importClient} connections={entries} /> : null}
        {selection.tab === 'status' && selection.status === 'capture' ? <ChangeCapturePanel client={cdcClient} moveClient={importClient} connections={entries} /> : null}
        {selection.tab === 'status' && selection.status === 'replication' ? <ReplicationPanel client={replClient} connections={entries} /> : null}
        {selection.tab === 'status' ? <StatusSurface id={selection.status} /> : null}
      </Box>
    </Box>
  );
}

DataDeveloperSurface.propTypes = {client: PropTypes.object, sourceClient: PropTypes.object, moveClient: PropTypes.object, pipelineClient: PropTypes.object, captureClient: PropTypes.object, replicationClient: PropTypes.object};
