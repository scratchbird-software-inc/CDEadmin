/////////////////////////////////////////////////////////////
// CDEadmin AI tool catalog, host-backed.
//
// The host publishes the tools a model is offered and carries out a tool call. It offers only the commands a host route
// carries: ScratchRobin commands that run in the browser are not AI-eligible (owner rule), so the page no longer publishes or
// runs them for an AI. Read-service tools that exist only in the page (such as Discovery search) stay with the page's own
// registry; they are offered here with the most cautious approval rule (review) because the page no longer holds the
// policies that used to narrow it.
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
  constructor({host, local}={}) {
    if(!host || typeof host.tools !== 'function') throw new TypeError(
      'The host tool catalog requires the AI host client.');
    if(!local || typeof local.invokeReadTool !== 'function' || !local.readTools) throw new TypeError(
      'The host tool catalog requires the page read-tool registry.');
    this.host = host; this.local = local; this.hostBacked = true;
    this.commands = local.commands; this.readTools = local.readTools;
  }

  async publish(context={}) {
    const answer = await this.host.tools(scopeOf(context));
    const own = this.readTools.published({currentUser: context.currentUser, ...context}, 'review');
    return immutable([...answer.tools, ...own].sort((left, right) => left.toolName.localeCompare(right.toolName)));
  }

  /** A proposal exists only for a tool the host offers this person now. */
  async propose({commandId, arguments: args}, context={}) {
    const offered = (await this.host.tools(scopeOf(context))).tools.find((tool) => tool.commandId === commandId);
    if(!offered) throw new Error('The requested ScratchRobin command is not AI-eligible.');
    return immutable({schema: 'cdeadmin.ai-command-proposal.v1', commandId: offered.commandId,
      arguments: immutable({...args}), riskClass: offered.riskClass, authority: 'host'});
  }

  /** The host takes its own authorization decision; any decision the caller holds is not used. */
  async invokeCommand(commandId, args, _decision, context={}) {
    return immutable(await this.host.invokeTool(scopeOf(context), commandId, args));
  }

  invokeReadTool(readToolId, args, context={}) { return this.local.invokeReadTool(readToolId, args, context); }
}
