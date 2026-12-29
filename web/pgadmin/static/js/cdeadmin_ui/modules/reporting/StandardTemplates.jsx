/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The five standard templates (docs/REPORTING.md section 10, RP-D13): shipped with the application and read-only. Copying one makes the person's own template at work
// in progress; sections whose data does not exist yet say so in the generated report.

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {reportError} from './reportClient';
import {reportSelection} from './reportSelection';

export default function StandardTemplates({client, can, onChanged}) {
  const [items, setItems] = useState([]);
  const [message, setMessage] = useState(null);
  useEffect(() => {
    let live = true;
    if (typeof client.standard !== 'function') return undefined;
    client.standard().then((answer) => { if (live) setItems(answer.items); }).catch((e) => { if (live) setMessage(reportError(e).message); });
    return () => { live = false; };
  }, [client]);
  const copy = async (item) => {
    setMessage(null);
    try {
      const made = await client.copyStandard(item.key, undefined);
      onChanged(); reportSelection.set({templateId: made.id});
    } catch (e) { setMessage(reportError(e).message); }
  };
  if (!items.length && !message) return null;
  return (
    <Box component="section" aria-label={gettext('Standard templates')} sx={{marginBottom: 2}}>
      <strong>{gettext('Standard templates')}</strong>
      <div>{gettext('These come with the application and cannot be changed. Copy one to make your own.')}</div>
      {message ? <div role="alert">{message}</div> : null}
      <ul style={{margin: '8px 0', padding: 0, listStyle: 'none'}}>
        {items.map((item) => (
          <li key={item.key} style={{display: 'flex', gap: 12, alignItems: 'center', flexWrap: 'wrap', padding: '4px 0'}}>
            <span><strong>{item.name}</strong>: {item.description} ({gettext('standard version')} {item.version}, {item.classification})</span>
            {can ? <Button aria-label={`${gettext('Copy')} ${item.name}`} onClick={() => copy(item)}>{gettext('Copy to my templates')}</Button> : null}
          </li>))}
      </ul>
    </Box>
  );
}

StandardTemplates.propTypes = {client: PropTypes.object.isRequired, can: PropTypes.bool, onChanged: PropTypes.func.isRequired};
