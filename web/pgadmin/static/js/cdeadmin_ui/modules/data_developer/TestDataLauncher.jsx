/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Test data in Data Developer (docs/DATA_DEVELOPER.md DD-TD-01, DD-TD-02). The generation dialogs are each engine's own (they are the
// ones the engine's tools menu opens); this lists the connected databases and opens that dialog for the one chosen. Which dialog it is
// comes from the engine's tools.json through the host, so this screen names no engine.

import {useState} from 'react';
import PropTypes from 'prop-types';
import {Button} from '../../primitives/Button';
import {Box, Stack} from '../../primitives/Layout';
import {maskedCopyError} from './maskedCopyClient';

export default function TestDataLauncher({client, connections = []}) {
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(null);

  const open = async (connection) => {
    setBusy(connection.id); setMessage(null);
    try {
      const tool = await client.testDataTool(connection.serverId);
      if (!tool?.tab) throw new Error('This engine has no test-data tool.');
      connection.openTool(tool.tab);
    } catch (error) {
      setMessage(maskedCopyError(error));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Box sx={{padding: 2}} data-testid="test-data-launcher">
      <Stack sx={{gap: 1.5}}>
        <p style={{margin: 0}}>
          Generate repeatable test data for a connected database. The dialog is the one the database&apos;s own tools menu opens.
        </p>
        {connections.length === 0 ? <p style={{margin: 0}}>No database is connected. Connect one in the Data Navigator first.</p> : null}
        {connections.map((connection) => (
          <Box key={connection.id} sx={{display: 'flex', alignItems: 'center', gap: 2}}>
            <span style={{minWidth: 280}}>{connection.engine ? `${connection.engine} - ${connection.label}` : connection.label}</span>
            <Button aria-label={`Generate test data for ${connection.label}`} onClick={() => open(connection)}
              disabled={busy === connection.id || typeof connection.openTool !== 'function'}>
              Generate test data
            </Button>
          </Box>
        ))}
        {message ? <div role="alert">{message}</div> : null}
      </Stack>
    </Box>
  );
}

TestDataLauncher.propTypes = {client: PropTypes.object.isRequired, connections: PropTypes.array};
