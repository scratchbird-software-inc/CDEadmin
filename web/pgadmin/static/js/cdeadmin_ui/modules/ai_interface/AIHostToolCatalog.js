/////////////////////////////////////////////////////////////
// CDEadmin AI tool catalog, host-backed.
//
// The host publishes the tools a model is offered and carries out a tool call. It offers only the commands a host route
// carries: ScratchBird Studio commands that run in the browser are not AI-eligible (owner rule), so the page no longer publishes or
// runs them for an AI. The page holds no tool registry of its own: Discovery search and the other read tools a model may
// use are carried by the host (its index, its decisions).
/////////////////////////////////////////////////////////////

import {immutable, platformValue} from '../../platform/serviceUtils';

function scopeOf(context={}) {
  const projectKey = context.projectId ?? context.project?.id;
  const agentProfileId = context.agentProfileId ?? context.agentProfile?.profileId;
  if(!projectKey || !agentProfileId) throw new Error(
    'AI tools are offered for a project and an agent profile.');
  return {projectKey: platformValue(projectKey, 'AI project', 256),
    agentProfileId: platformValue(agentProfileId, 'AI agent profile', 256)};
}

export class AIHostToolCatalog {
  constructor({host}={}) {
    if(!host || typeof host.tools !== 'function') throw new TypeError(
      'The host tool catalog requires the AI host client.');
    this.host = host; this.hostBacked = true;
  }

  async publish(context={}) {
    const answer = await this.host.tools(scopeOf(context));
    return immutable([...answer.tools].sort((left, right) => left.toolName.localeCompare(right.toolName)));
  }

  /** A proposal exists only for a tool the host offers this person now. */
  async propose({commandId, arguments: args}, context={}) {
    const offered = (await this.host.tools(scopeOf(context))).tools.find((tool) => tool.commandId === commandId);
    if(!offered) throw new Error('The requested ScratchBird Studio command is not AI-eligible.');
    return immutable({schema: 'cdeadmin.ai-command-proposal.v1', commandId: offered.commandId,
      arguments: immutable({...args}), riskClass: offered.riskClass, authority: 'host'});
  }

  /** The host takes its own authorization decision; any decision the caller holds is not used. */
  async invokeCommand(commandId, args, _decision, context={}) {
    return immutable(await this.host.invokeTool(scopeOf(context), commandId, args));
  }
}
