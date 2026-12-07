/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Work Navigator (docs/PROJECT_MANAGER.md PM-D19): the Project Manager's left drawer. Today it holds what is built: Assets, with each
// asset type and its count. Work, Milestones, Releases, Incidents and Runbooks are added when their screens exist; a node with no screen
// behind it is not shown.

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import {Box} from '../../primitives/Layout';
import {TreeRow} from '../../navigation/AdvancedNavigation';
import {WorkClient, workErrorMessage} from './workClient';
import {useWorkSelection, workSelection} from './workSelection';

export default function WorkNavigator({client}) {
  const work = useMemo(() => client || new WorkClient(), [client]);
  const selection = useWorkSelection();
  const [types, setTypes] = useState([]);
  const [error, setError] = useState(null);
  const [open, setOpen] = useState(true);

  useEffect(() => {
    let live = true;
    work.types().then((list) => { if (live) { setTypes(list); setError(null); } }).catch((e) => { if (live) setError(workErrorMessage(e)); });
    return () => { live = false; };
  }, [work, selection.changes]);

  return (
    <Box role="tree" aria-label="Work Navigator" data-testid="work-navigator">
      <TreeRow level={1} label="Assets" expandable expanded={open} onToggle={() => setOpen(!open)}
        selected={selection.tab === 'assets' && !selection.typeId} onSelect={() => workSelection.set({tab: 'assets'})} />
      {open ? types.map((type) => (
        <TreeRow key={type.id} level={2} label={type.name} trailing={typeof type.asset_count === 'number' ? String(type.asset_count) : undefined}
          selected={selection.typeId === type.id} onSelect={() => workSelection.set({typeId: type.id, tab: 'assets'})}
          onOpen={() => workSelection.set({typeId: type.id, tab: 'assets'})} />
      )) : null}
      {error ? <div role="alert" style={{padding: 8}}>{error}</div> : null}
    </Box>
  );
}

WorkNavigator.propTypes = {client: PropTypes.object};
