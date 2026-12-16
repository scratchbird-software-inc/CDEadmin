/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The SQL Editor's way to the governed AI host (docs/AI_SQL_EDITOR_HANDOFF_DESIGN.md). It carries a question and what the person chose to
 * share; it never carries a key, a policy or a scope definition (the host loads those). Replies are drafts: nothing here runs SQL.
 */

import getApiInstance from 'sources/api_instance';

/** The state the panel shows, from the host's status reply or its refusal. */
export function assistantState(status, failure) {
  if (failure) {
    const text = String(failure);
    if (/ai\.use\b/.test(text) && !/use_sensitive/.test(text)) return {kind: 'not_permitted', reason: text};
    return {kind: 'error', reason: text};
  }
  if (!status) return {kind: 'loading'};
  if (!status.enabled) return {kind: 'disabled', reason: 'AI is not enabled by your administrator.'};
  if (!status.ready) {
    const providers = (status.providers || []).filter((p) => p.available);
    return providers.length ? {kind: 'setup', providers} :
      {kind: 'no_provider', reason: 'No AI provider is available. An administrator allows providers.'};
  }
  return {kind: 'ready'};
}

/** The fenced code blocks of a reply, in order. A block with no closing fence is still returned (a reply cut off at the limit). */
export function codeBlocks(text) {
  const blocks = [];
  const pattern = /```([A-Za-z0-9_+-]*)[^\S\n]*\n([\s\S]*?)(?:```|$)/g;
  let match;
  while ((match = pattern.exec(String(text || '')))) {
    const body = match[2].replace(/\s+$/, '');
    if (body) blocks.push({language: match[1].toLowerCase(), code: body});
  }
  return blocks;
}

/** The reply's text split into prose and code parts, for display. */
export function replyParts(text) {
  const parts = [];
  const source = String(text || '');
  const pattern = /```([A-Za-z0-9_+-]*)[^\S\n]*\n([\s\S]*?)(?:```|$)/g;
  let last = 0;
  let match;
  while ((match = pattern.exec(source))) {
    if (match.index > last) parts.push({kind: 'text', text: source.slice(last, match.index)});
    parts.push({kind: 'code', language: match[1].toLowerCase(), text: match[2].replace(/\s+$/, '')});
    last = pattern.lastIndex;
  }
  if (last < source.length) parts.push({kind: 'text', text: source.slice(last)});
  return parts.filter((p) => p.text.trim());
}

/**
 * What goes to the host as context. Each item is something the person saw and kept ticked; the host decides what the model may see.
 * ``shared`` is {sql, error, plan, dialect}. Empty parts are left out.
 */
export function contextItem(shared, scopeId, revision = '1') {
  const content = {};
  for (const key of ['sql', 'error', 'plan', 'dialect', 'objects']) {
    if (shared?.[key] && String(shared[key]).trim()) content[key] = shared[key];
  }
  return Object.keys(content).length ? [{scopeId, revision: String(revision), content}] : [];
}

function failure(error) {
  const data = error?.response?.data;
  return data?.errormsg || data?.message || error?.message || 'The request failed.';
}

export class SqlAssistantClient {
  constructor(api = getApiInstance()) {
    this.api = api;
    this.turn = 0;
  }

  async status() {
    try {
      const response = await this.api.get('/cdeadmin/ai/personal');
      return {status: response?.data?.data || null, failure: ''};
    } catch (error) {
      return {status: null, failure: failure(error)};
    }
  }

  async setUp({provider, model, runtimeClass = 'remote', credentialRef = ''}) {
    const response = await this.api.post('/cdeadmin/ai/personal', {
      provider, model, runtimeClass, ...(credentialRef ? {credentialRef} : {})});
    return response?.data?.data;
  }

  /** One question. ``setup`` is the host's answer from status/setUp; ``conversationId`` continues a conversation the host keeps. */
  async ask({setup, prompt, shared, conversationId = ''}) {
    const turnId = `sql-${Date.now().toString(36)}-${++this.turn}`;
    this.lastTurn = turnId;
    const body = {projectKey: setup.projectKey, assistantId: setup.assistantId, agentProfileId: setup.agentProfileId,
      mode: 'ask', prompt, turnId, contextItems: contextItem(shared, setup.scopeId),
      ...(conversationId ? {conversationId} : {conversation: true})};
    try {
      const response = await this.api.post('/cdeadmin/ai/ask', body);
      const data = response?.data?.data || {};
      return {text: data.output?.text || '', requiresHumanReview: Boolean(data.requiresHumanReview),
        conversationId: data.conversationId || conversationId || '', failure: ''};
    } catch (error) {
      return {text: '', requiresHumanReview: false, conversationId, failure: failure(error)};
    }
  }

  async cancel() {
    if (!this.lastTurn) return;
    try { await this.api.post('/cdeadmin/ai/ask/cancel', {turnId: this.lastTurn}); } catch { /* the question ends on its own */ }
  }
}
