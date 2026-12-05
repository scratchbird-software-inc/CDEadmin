/////////////////////////////////////////////////////////////
// CDEadmin direct AI queries, host-backed.
//
// The host compiles, classifies, authorizes and executes a query, and keeps what it returns as a result handle for the
// person who ran it. This service sends the request and shows the host's answer. A direct query has no plan, so the host
// refuses a mutation here; a mutation runs through a reviewed, approved plan.
/////////////////////////////////////////////////////////////

import {immutable, platformValue} from '../../platform/serviceUtils';

function scopeOf(context) {
  const projectKey = context.projectId ?? context.project?.id;
  const agentProfileId = context.agentProfileId ?? context.agentProfile?.profileId;
  if(!projectKey || !agentProfileId) throw new Error(
    'A direct AI query needs the project and the agent profile it runs under.');
  return {projectKey: platformValue(projectKey, 'AI project', 256),
    agentProfileId: platformValue(agentProfileId, 'AI agent profile', 256)};
}

export class AIHostQueryAuthority {
  constructor({host}={}) {
    if(!host || typeof host.compileQuery !== 'function') throw new TypeError(
      'The host query authority requires the AI host client.');
    this.host = host; this.reviews = new Map();
  }

  async compile(request, context={}) {
    const review = immutable(await this.host.compileQuery(scopeOf(context), request));
    this.reviews.set(review.queryId, {review, scope: scopeOf(context)});
    return review;
  }

  review(queryId) {
    const record = this.reviews.get(String(queryId));
    if(!record) throw new Error(`Unknown AI query: ${queryId}`);
    return record.review;
  }

  async execute(queryId, context={}) {
    const record = this.reviews.get(String(queryId));
    if(!record) throw new Error(`Unknown AI query: ${queryId}`);
    const evidence = context.approvalEvidence;
    const ids = evidence == null ? null : [].concat(evidence).map((item) => typeof item === 'string' ? item : item.approvalId);
    try { return immutable(await this.host.executeQuery(record.scope, queryId, ids)); }
    finally { this.reviews.delete(String(queryId)); }
  }

  async cancel(queryId) {
    const answer = await this.host.cancelQuery(queryId);
    this.reviews.delete(String(queryId));
    return immutable(answer);
  }
}
