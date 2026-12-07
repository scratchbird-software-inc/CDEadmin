/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Analytics Settings (docs/ANALYTICS_MODULE.md AN-ADM-01, AN-ADM-02): the administrator's configuration keys, what each does and what it is now. Read only:
 * these are set in the server configuration, not here. A secret is shown as set or not set, and a list of hosts or recipients as a count.
 */

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {megabytes} from './MonitorDialog';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};

export function SettingsDialog({open, client, onClose}) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!open) return;
    setError('');
    client.analyticsSettings().then(setData).catch((e) => setError(e.message));
  }, [open, client]);
  const groups = data ? [...new Set(data.keys.map((k) => k.group))] : [];
  return (
    <Dialog open={open} title={gettext('Analytics Settings')} size="large" validationError={error} onClose={onClose}
      actions={<Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>}>
      <Stack gap="standard">
        <Banner status="info">{gettext('These keys are set by the administrator in the server configuration. They are listed here so you can see why a control is off; they cannot be changed from this page.')}</Banner>
        {data ? (
          <Box role="region" aria-label={gettext('Allowances')}>
            <strong>{gettext('Allowances')}</strong>
            <Box>{`${gettext('Trash')}: ${megabytes(data.allowance.trash.used)} ${gettext('of')} ${megabytes(data.allowance.trash.limit)} (${gettext('change it under Library > Trash allowance')})`}</Box>
            <Box>{`${gettext('Result sets')}: ${gettext('allowance')} ${megabytes(data.allowance.results.limit)}${data.allowance.results.enforced ? '' : ` (${gettext('shown, not enforced')})`}`}</Box>
          </Box>) : null}
        {groups.map((group) => (
          <Box key={group} role="region" aria-label={group}>
            <strong>{group}</strong>
            <Box component="table" aria-label={`${group} ${gettext('settings')}`} sx={{width: '100%', borderCollapse: 'collapse'}}>
              <thead><tr>{[gettext('Key'), gettext('What it does'), gettext('Now')].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
              <tbody>
                {data.keys.filter((k) => k.group === group).map((k) => (
                  <tr key={k.key}>
                    <td style={cell}><code>{k.key}</code></td><td style={cell}>{k.meaning}</td>
                    <td style={cell}>{k.value}{k.source === 'default' ? ` (${gettext('default')})` : ''}</td>
                  </tr>))}
              </tbody>
            </Box>
          </Box>))}
      </Stack>
    </Dialog>
  );
}
SettingsDialog.propTypes = {open: PropTypes.bool, client: PropTypes.object.isRequired, onClose: PropTypes.func.isRequired};
