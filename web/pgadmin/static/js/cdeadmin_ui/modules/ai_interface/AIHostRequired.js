/////////////////////////////////////////////////////////////
// CDEadmin AI interface: what stands in for a host authority when there is no host.
//
// Plans, approvals, runs, direct queries and result handles are decided and held by the host. The page no longer has
// an authority of its own for them, so a page built without the host (no application API) refuses every one of
// those requests with a plain reason instead of deciding it locally.
/////////////////////////////////////////////////////////////

import {AIExecutionFailure} from './AILifecycleContracts';

// ``empty`` maps the reads that answer with nothing when there is no host (a list of plans, a map of runs), so a
// screen still opens; every other member refuses.
export function hostRequired(label, empty={}) {
  const refuse = () => { throw new AIExecutionFailure('INTERNAL_ORCHESTRATOR_ERROR',
    `${label} is decided by the host, and the host is not available.`); };
  return new Proxy({}, {get: (_target, name) => {
    if(typeof name !== 'string' || name === 'then' || name === 'dispose') return undefined;
    return name in empty ? empty[name] : refuse;
  }});
}
