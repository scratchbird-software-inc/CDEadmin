/////////////////////////////////////////////////////////////
// CDEadmin AI model call, host-backed.
//
// The host calls the model: it builds the governed request from the project's assistant and the agent's policies,
// takes the emergency, model-health and data-egress decisions, calls the provider with a credential the host resolves
// (the page never sees one), and admits the answer (claims need evidence, proposed tool calls only from the assistant's
// allowlist). Nothing the model proposes is run. These two functions are the runtime's session responder and model
// tester; they send a request and return what the host answered.
//
// The host answers one question at a time; the session's earlier messages are kept in the page and are not sent
// to the model (conversations follow as step 5), and a session context item must be a saved context scope of the
// assistant (its content is not sent from the page).
/////////////////////////////////////////////////////////////

import {platformValue} from '../../platform/serviceUtils';

export function hostSessionResponder(host) {
  if(!host || typeof host.ask !== 'function') throw new TypeError(
    'The host session responder requires the AI host client.');
  return async ({session, prompt, context, signal}) => {
    const projectKey = platformValue(session.projectId, 'AI session project', 256);
    const agentProfileId = platformValue(session.agentProfileRef, 'AI agent profile', 256);
    return host.ask({projectKey, agentProfileId}, {prompt, mode: session.mode,
      contextItems: context.map((item) => ({scopeId: item.reference}))}, {signal});
  };
}

export function hostModelTester(host) {
  if(!host || typeof host.testModel !== 'function') throw new TypeError(
    'The host model tester requires the AI host client.');
  return async (profile, context={}) => {
    const projectKey = platformValue(context.projectId, 'AI project', 256);
    return host.testModel({projectKey}, platformValue(profile.profileId, 'AI model profile', 256));
  };
}
