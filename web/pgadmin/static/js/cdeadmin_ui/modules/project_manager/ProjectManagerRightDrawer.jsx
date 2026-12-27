/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The Project Manager right drawer (docs/UI_PROJECT_MANAGER_SCREENS.md, Assets): the selected asset, with its history and relationships. The asset is chosen with
// Details on a row of the grid; the drawer and the grid share it through ``workSelection``. The host decides what the history and relationships are; this shows them.

import {useMemo} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import AssetDetails from './AssetDetails';
import {WorkClient} from './workClient';
import {useWorkSelection, workSelection} from './workSelection';

export default function ProjectManagerRightDrawer({client}) {
  const selection = useWorkSelection();
  const work = useMemo(() => client || new WorkClient(), [client]);
  const asset = selection.asset;
  if (!asset) {
    return <Box sx={{padding: 2}} role="note">{gettext('No asset is chosen. Choose Details on a row of the Assets grid to see its history and relationships here.')}</Box>;
  }
  return (
    <Box sx={{padding: 1}} data-testid="pm-right-drawer">
      <AssetDetails key={asset.id} client={work} asset={asset} onClose={() => workSelection.set({asset: null})} onChanged={() => workSelection.changed()} />
    </Box>
  );
}
ProjectManagerRightDrawer.propTypes = {client: PropTypes.object};
