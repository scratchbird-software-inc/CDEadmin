/////////////////////////////////////////////////////////////
// CDEadmin AI host client: the page's only door to the host's AI decisions.
//
// The host (cdeadmin/ai_governance) decides authorization, approval, plan lifecycle and execution
// (docs/AI_HOST_AUTHORITY_DESIGN.md). This client sends a request and returns what the host
// answered. It reads no policy, computes no decision and keeps no authority of its own.
/////////////////////////////////////////////////////////////

import {platformValue} from '../../platform/serviceUtils';

export class AIHostError extends Error {
  constructor(error) {
    const response = error?.response?.data;
    super(response?.errormsg || error?.message || 'The AI host request failed.');
    this.name = 'AIHostError';
    this.category = response?.category || 'HOST_REQUEST_FAILED';
    this.status = error?.response?.status ?? 0;
    this.cause = error;
  }
}

const ROOT = '/cdeadmin/ai';

function segment(value, label) {
  return encodeURIComponent(platformValue(value, label, 256));
}

export class AIHostClient {
  constructor(api) {
    if(!api || typeof api.get !== 'function' || typeof api.post !== 'function') throw new TypeError(
      'The AI host client requires the application API.');
    this.api = api;
  }

  async _call(request) {
    let response;
    try { response = await request(); } catch(error) { throw new AIHostError(error); }
    if(response?.data?.success === 0) throw new AIHostError({response});
    return response?.data?.data;
  }

  post(path, body={}, config=null) {
    return this._call(() => config ? this.api.post(`${ROOT}/${path}`, body, config) :
      this.api.post(`${ROOT}/${path}`, body));
  }
  get(path) { return this._call(() => this.api.get(`${ROOT}/${path}`)); }
  put(path, body={}) {
    if(typeof this.api.put !== 'function') throw new TypeError('The application API cannot send a PUT request.');
    return this._call(() => this.api.put(`${ROOT}/${path}`, body));
  }

  // plans
  planStatus(scope) { return this.post('plans/status', scope); }
  validatePlan(scope) { return this.post('plans/validate', scope); }
  approvePlan(scope, {requirementId, method, confirmationText}) {
    return this.post('plans/approve', {...scope, requirementId, method, confirmationText});
  }
  rejectPlan(scope, reason) { return this.post('plans/reject', {...scope, reason}); }
  runPlan(scope, options={}) { return this.post('plans/run', {...scope, ...options}); }
  contextRevision(scope, connectorIds) {
    return this.post('context-revision', {...scope, connectorIds});
  }

  // runs (visible only to the person who started them)
  run(runId) { return this.get(`runs/${segment(runId, 'AI run ID')}`); }
  cancelRun(runId) { return this.post(`runs/${segment(runId, 'AI run ID')}/cancel`); }
  stepResult(runId, stepId) {
    return this.get(`runs/${segment(runId, 'AI run ID')}/results/${segment(stepId, 'AI step ID')}`);
  }

  // one authorization decision (the seventeen checks) for an operation
  authorize(scope, connectorId, operation) {
    return this.post('authorize', {...scope, connectorId, operation});
  }

  // the model: a governed question (the host builds the request, calls the model and admits the answer) and a model test
  ask(scope, body, {signal}={}) { return this.post('ask', {...scope, ...body}, signal ? {signal} : null); }
  // the host's record of a person's conversations (only their own; closing ends one, it stays readable)
  conversations(projectKey) { return this.get(`conversations?projectKey=${encodeURIComponent(projectKey)}`); }
  conversation(conversationId) { return this.get(`conversations/${segment(conversationId, 'AI conversation')}`); }
  closeConversation(conversationId) {
    return this.post(`conversations/${segment(conversationId, 'AI conversation')}/close`);
  }
  cancelAsk(turnId) { return this.post('ask/cancel', {turnId}); }
  // bounded background runs the host goes on with whether or not the page stays open (the starter's own, or an administrator's)
  startBackground(scope, body) { return this.post('background/start', {...scope, ...body}); }
  backgroundRuns(projectKey) { return this.get(`background?projectKey=${encodeURIComponent(projectKey)}`); }
  backgroundRun(runId) { return this.get(`background/${segment(runId, 'AI background run')}`); }
  cancelBackground(runId) { return this.post(`background/${segment(runId, 'AI background run')}/cancel`); }
  testModel(scope, modelProfileId) { return this.post('models/test', {...scope, modelProfileId}); }

  // the tools a model is offered, and carrying out a call (only commands a host route carries)
  tools(scope) { return this.post('tools', scope); }
  invokeTool(scope, commandId, args) { return this.post('tools/invoke', {...scope, commandId, arguments: args}); }

  // direct queries and the results they leave (a result is used through its handle)
  compileQuery(scope, request) { return this.post('queries/compile', {...scope, request}); }
  query(queryId) { return this.get(`queries/${segment(queryId, 'AI query ID')}`); }
  executeQuery(scope, queryId, approvalIds) {
    return this.post(`queries/${segment(queryId, 'AI query ID')}/execute`,
      approvalIds ? {...scope, approvalIds} : {...scope});
  }
  cancelQuery(queryId) { return this.post(`queries/${segment(queryId, 'AI query ID')}/cancel`); }
  resultDescriptor(handleId) { return this.get(`results/${segment(handleId, 'AI result handle')}`); }
  resultSlice(handleId, bounds) { return this.post(`results/${segment(handleId, 'AI result handle')}/slice`, bounds); }
  resultStatistics(handleId, fields) {
    return this.post(`results/${segment(handleId, 'AI result handle')}/statistics`, {fields});
  }
  revokeResult(handleId) {
    return this._call(() => this.api.delete(`${ROOT}/results/${segment(handleId, 'AI result handle')}`));
  }

  // connectors: the stored profile is named by id; the host reads it, the page never sends its content
  syncConnectors(projectKey) { return this.post('connectors/sync', {projectKey}); }
  connectorAction(action, projectKey, connectorId) {
    return this.post(`connectors/${action}`, {projectKey, connectorId});
  }

  // which result columns are sensitive (an administrator's rules, kept by the host)
  columnRules(projectKey) { return this.get(`column-rules?projectKey=${encodeURIComponent(projectKey)}`); }
  changeColumnRule(body) { return this.post('column-rules', body); }

  // keys the host keeps in its own vault (the value is sent once and never comes back; only the names are listed)
  secretNames() { return this.get('secrets'); }
  putSecret(name, value) { return this.put(`secrets/${encodeURIComponent(name)}`, {value}); }

  // the names of tables and columns the host has indexed for a model to search (names only, never data)
  discoveryIndex(projectKey) { return this.get(`discovery?projectKey=${encodeURIComponent(projectKey)}`); }
  refreshDiscoveryIndex(body) { return this.post('discovery/refresh', body); }

  // emergency state and the administrator's actions
  emergency() { return this.get('emergency'); }
  emergencyAction(action, body={}) { return this.post('emergency', {action, ...body}); }

  // which Data Manager connections the AI was given, and which are up
  connections() { return this.get('connections'); }
  startConnection(connectionId) { return this.post('connections/start', {connectionId}); }
}
