/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Gives a framework workspace the person's connected databases as its resources, and registers the host adapter for their engines. The list
// follows the connections: opening or closing one updates it. A failure is shown; the workspace still opens.

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';

import gettext from 'sources/gettext';
import {useSQLConnections} from '../../../editors/SQLConnections';
import {Box} from '../../../primitives/Layout';

export default function HostResources({load, initial=[], children}) {
  const {entries} = useSQLConnections();
  const [state, setState] = useState({resources: initial, error: ''});
  const key = entries.map((item) => `${item.serverId}:${item.databaseTargetId ?? ''}:${item.label}`).join('|');
  useEffect(() => {
    let current = true;
    load(entries).then((resources) => current && setState({resources, error: ''}))
      .catch((error) => current && setState({resources: initial, error: error.message}));
    return () => { current = false; };
  }, [key, load]);
  return (
    <Box sx={{display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0}}>
      {state.error ? <Box role="alert" sx={{p: 1, color: 'error.main'}}>{`${gettext('The connected databases could not be listed.')} ${state.error}`}</Box> : null}
      {entries.length ? null : <Box role="status" sx={{p: 1}}>{gettext('No database is available here yet. Open a database\'s SQL editor in the Data Navigator and it is listed.')}</Box>}
      <Box sx={{flex: 1, minHeight: 0}}>{children(state.resources)}</Box>
    </Box>
  );
}

HostResources.propTypes = {load: PropTypes.func.isRequired, initial: PropTypes.any, children: PropTypes.func.isRequired};
