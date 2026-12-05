#########################################################################
#
# CDEadmin AI governance on the host: conversations.
#
# A conversation is the host's record of a session's turns. It is kept in the sealed event log, one event per
# turn, so the page cannot edit what the model is later shown as history. The host mints the id; a conversation
# belongs to the user who started it, to one project and to one agent profile, and a turn from anyone else, or
# under another project or agent, is refused. The history sent to the model is the person's prompts and the
# answers' text only (never context content), newest turns kept within a budget.
#
#########################################################################

from __future__ import annotations

from typing import Any

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .common import GovernanceError, platform_value

KIND = 'conversation.turn'
MAX_TURNS = 20
MAX_CHARS = 24000


class Conversations:
    def __init__(self, events, *, max_turns: int = MAX_TURNS, max_chars: int = MAX_CHARS):
        self._events = events
        self.max_turns = max_turns
        self.max_chars = max_chars

    @staticmethod
    def start() -> str:
        return uuid7()

    def turns(self, conversation_id, user_id, *, project=None, agent=None) -> list[dict[str, Any]]:
        """The turns of a conversation the user owns. An id the host never issued, or another user's, is refused."""
        conversation_id = platform_value(conversation_id, 'AI conversation', 64)
        events = self._events.by_ref(KIND, conversation_id)
        if not events:
            raise GovernanceError('Unknown AI conversation.')
        if any(event['user_id'] != str(user_id) for event in events):
            raise GovernanceError('Unknown AI conversation.')      # no hint that it exists for someone else
        first = events[0]['payload']
        if project is not None and first['projectKey'] != project:
            raise GovernanceError('The conversation belongs to another project.')
        if agent is not None and first['agentProfileId'] != agent:
            raise GovernanceError('The conversation belongs to another agent profile.')
        return [{'at': event['created_at'], **event['payload']} for event in events]

    def history(self, conversation_id, user_id, *, project, agent) -> list[dict[str, str]]:
        """What the model is shown of the earlier turns: the newest that fit, oldest first."""
        kept: list[dict[str, str]] = []
        used = 0
        for turn in reversed(self.turns(conversation_id, user_id, project=project, agent=agent)[-self.max_turns:]):
            size = len(turn['prompt']) + len(turn['answer'])
            if kept and used + size > self.max_chars:
                break
            kept.append(turn)
            used += size
        return [item for turn in reversed(kept)
                for item in ({'role': 'user', 'text': turn['prompt']}, {'role': 'assistant', 'text': turn['answer']})]

    def record(self, conversation_id, user_id, *, project, agent, assistant, mode, prompt, result) -> dict[str, Any]:
        output = result['output']
        return self._events.append(KIND, user_id, subject_id=project, ref_id=conversation_id, payload={
            'projectKey': project, 'agentProfileId': agent, 'assistantId': assistant, 'mode': mode,
            'prompt': prompt, 'answer': output['text'], 'outputType': output['type'], 'digest': result['digest'],
            'provider': result['provider'], 'model': result['model'],
            'proposedToolInvocations': len(result['proposedToolInvocations']),
            'toolCallsMade': result.get('toolCallsMade', [])})
