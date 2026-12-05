/////////////////////////////////////////////////////////////
// CDEadmin AI model call, host-backed.
//
// The host calls the model: it builds the governed request from the project's assistant and the agent's policies,
// takes the emergency, model-health and data-egress decisions, calls the provider with a credential the host resolves
// (the page never sees one), and admits the answer (claims need evidence, proposed tool calls only from the assistant's
// allowlist). Nothing the model proposes is run. These two functions are the runtime's session responder and model
// tester; they send a request and return what the host answered.
//
// The host keeps the conversation (its turns are in the sealed event log, owned by the user, one project and one agent
// profile) and shows the model the earlier turns itself; the page only holds the conversation's id. A session context
// item must be a saved context scope of the assistant (its content is not sent from the page).
/////////////////////////////////////////////////////////////

import {platformValue} from '../../platform/serviceUtils';

export function hostSessionResponder(host) {
  if(!host || typeof host.ask !== 'function') throw new TypeError(
    'The host session responder requires the AI host client.');
  return async ({session, prompt, context, signal}) => {
    const projectKey = platformValue(session.projectId, 'AI session project', 256);
    const agentProfileId = platformValue(session.agentProfileRef, 'AI agent profile', 256);
    // the host keeps the conversation: the first turn asks it to start one, later turns name it, and the host (not the
    // page) supplies the earlier turns to the model
    const thread = session.conversationId ? {conversationId: session.conversationId} : {conversation: true};
    return host.ask({projectKey, agentProfileId}, {prompt, mode: session.mode, ...thread,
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
