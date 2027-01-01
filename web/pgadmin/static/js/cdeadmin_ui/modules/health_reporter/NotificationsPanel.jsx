/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// Notifications (docs/HEALTH_REPORTER.md 5.3, HR-NAG-NOT-01, 02, 04, 05): who the engine decided to tell about a change, and who it kept quiet and why. Nothing is
// delivered yet (the tray, e-mail and notification commands are not built), and the page says so; a row that was decided is a notice that would have gone out.

import {useEffect, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Box} from '../../primitives/Layout';
import {healthError} from './healthClient';

const KIND = () => ({problem: gettext('Problem'), recovery: gettext('Recovery'), reminder: gettext('Reminder'), 'flapping-start': gettext('Flapping started'), 'flapping-stop': gettext('Flapping stopped')});
const when = (t) => new Date(t * 1000).toLocaleString();

export default function NotificationsPanel({client, changes}) {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let live = true;
    client.notifications().then((a) => { if (live) { setItems(a.items); setError(null); } }).catch((e) => { if (live) setError(healthError(e).message); });
    return () => { live = false; };
  }, [client, changes]);
  if (error) return <div role="alert" style={{padding: 8}}>{error}</div>;
  if (!items) return <Box sx={{padding: 2}}>{gettext('Reading…')}</Box>;
  const kinds = KIND();
  return (
    <Box data-testid="health-notifications" sx={{padding: 2}}>
      <p role="status" style={{margin: '0 0 8px'}}>{gettext('Only the tray is built; e-mail and commands are not, so nothing leaves Studio. "Would be told" rows are notices the engine decided on, with what happened to each; "Kept quiet" rows say why not.')}</p>
      {items.length === 0 ? <div>{gettext('No notification has been decided yet. They appear when the engine is running and a hard problem, a recovery or flapping happens.')}</div> : (
        <table aria-label={gettext('Notifications')} style={{borderCollapse: 'collapse', width: '100%'}}>
          <thead><tr>{[gettext('When'), gettext('Object'), gettext('Kind'), gettext('State'), gettext('Contact'), gettext('Outcome'), gettext('Why')].map((h) => <th key={h} scope="col" style={{textAlign: 'left'}}>{h}</th>)}</tr></thead>
          <tbody>{items.map((n) => (
            <tr key={n.id}><td>{when(n.at)}</td><td>{n.key}</td><td>{kinds[n.kind] || n.kind}</td><td>{n.state}</td><td>{n.contact || '-'}</td>
              <td>{n.outcome === 'decided' ? gettext('Would be told') : gettext('Kept quiet')}</td><td>{n.reason || n.delivery}</td></tr>))}</tbody>
        </table>)}
    </Box>
  );
}
NotificationsPanel.propTypes = {client: PropTypes.object.isRequired, changes: PropTypes.number};
