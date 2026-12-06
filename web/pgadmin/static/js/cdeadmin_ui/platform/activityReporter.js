/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// ETL and CDC run in the page, so the host cannot see how a run ended. This reports the end of each run to the person's own activity
// journal (docs/PROJECT_MANAGER.md PM-D12): the kind, the run id and the outcome word, nothing of what the run moved. It is best
// effort: a journal that cannot be written never disturbs a run.

import getApiInstance from 'sources/api_instance';
import {platformEventService} from './PlatformRegistry';

export const ACTIVITY_RUNS_URL = '/cdeadmin/activity/runs';

const ETL_OUTCOMES = Object.freeze({succeeded: 'ok', failed: 'failed', cancelled: 'cancelled'});
// A CDC run is long lived: its failure and its stop are its ends. A stop is the person's own act, so it is information, not success.
const CDC_OUTCOMES = Object.freeze({failed: 'failed', stopped: 'info'});

const attached = new WeakSet();

export function attachActivityReporter({events = platformEventService, api} = {}) {
  if(attached.has(events)) return () => {};
  attached.add(events);
  const sent = new Set();
  const report = async(kind, runId, outcome) => {
    if(!runId || !outcome) return;
    const key = `${kind}:${runId}:${outcome}`;
    if(sent.has(key)) return;
    sent.add(key);
    try {
      await (api || getApiInstance()).post(ACTIVITY_RUNS_URL, {kind, run_id: String(runId), outcome});
    } catch(error) { /* the journal is a convenience */ }
  };
  const offs = [
    events.subscribe('etl.run.completed', (event) => report('etl', event.payload.runId, ETL_OUTCOMES[event.payload.state])),
    events.subscribe('cdc.run.state_changed', (event) => report('cdc', event.payload.runId, CDC_OUTCOMES[event.payload.state])),
  ];
  return () => { offs.forEach((off) => off()); attached.delete(events); };
}
