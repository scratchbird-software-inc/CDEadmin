# AI in the SQL Editor: hand-off to the governed host, and retiring the Query Tool chat

Date: 2026-12-15. Status: **design and findings; no code written.** Owner direction: the new interface must have an AI assistant (2026-12-15). Related: `docs/QUERY_TOOL_FEATURE_DIFF.md` section 10, `docs/AI_HOST_AUTHORITY_DESIGN.md`, `docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md`, `docs/en_US/ui_standard.rst` (C5: no two implementations).

## 1. What exists (read from the source, not run)

Three separate AI code paths, and only one is wired to anything a user can reach in the SQL editor.

| Path | Where | State |
|---|---|---|
| **Legacy Query Tool chat** | `pgadmin/llm/` (providers anthropic, docker, ollama, openai; database tools; report generator), route `sqleditor.nlq_chat_stream` (server-sent events), `NLQChatPanel.jsx`. Preferences under the inherited PostgreSQL tree. | Working path in the legacy Query Tool. Inherited from pgAdmin. Not governed by the host's AI policy. |
| **Governed host** | `cdeadmin/ai_governance/` (about 7,800 lines): `POST /cdeadmin/ai/ask`, conversations, tool loop, plans and approvals, connectors, results with row egress rules, column rules, discovery, emergency stop, vault, audit event log, bounded background runs. Provider transport and families reused from BI drafting. | Built and covered by tests with fake transports (`tools/tests/test_ai_governance_gateway.py`). Off until `CDEADMIN_AI_ENABLED` is set and a provider host is allowed. |
| **Governed page module** | `cdeadmin_ui/modules/ai/` (`AIService`, `AIWorkspace`, assistant dock). | A framework with no model adapter registered anywhere; the design note of 4 December says the same. I found **no caller of `/cdeadmin/ai/ask` in the page code**. The module is permission-gated and does not appear in the demo user's menu (finding 76 in `ALPHA400_FINDINGS.md`). |
| BI drafting | `bi_jobs/ai/` | Separate switch and host list by owner decision. Not part of this hand-off. |

So the "new" AI interface is a host with no front end. Retiring `pgadmin.llm` before a front end exists would leave **no working AI anywhere**. The order matters: connect first, retire after.

## 2. What the host needs for one question

From the `/ask` route and its test:

- The signed-in user holds `ai.use`; AI is enabled by the administrator; the provider's host is on the allowed list; the model profile is approved for the data's sensitivity.
- A **project** that holds an assistant asset (`cdeadmin.ai.v1`), an agent profile (model profile, data policy, tool policy, budget policy, approval policy) and saved context scopes. The request names `projectKey`, optionally `assistantId`, `agentProfileId`, `mode`, `prompt`, `contextItems[]` (`scopeId`, `revision`, `content`), and `conversationId`.
- Reply: `data.output.text`, `requiresHumanReview`, tool-call counts, and a `conversationId` when the host keeps the conversation. Generated changes come back labelled as drafts; claims need evidence (output admission).
- The model never sees rows of its own results unless the data policy allows it (row egress), and credentials never reach the page.

## 3. Proposed hand-off

**One entry, two destinations.** "Ask AI..." in the SQL Editor's Edit group (and the editor context menu), sharing one command id with the AI Assistant module (`ai.ask`). It opens the right drawer, the same drawer the Snippets, History and Builder panels use, as an "AI" panel (no new window, per rule C3 and I6).

1. **Context sent** (all optional, each shown to the user before sending and removable): the selected SQL or the whole editor text; the connection's object names and column types for the objects the SQL references (from the catalog the editor already holds, as `contextItems` with a revision); the last error message; the current plan text. Result rows are never sent by the page; if the model needs them it uses the host's governed tools.
2. **Reply handling.** Text and code blocks. Each SQL block has **Insert at cursor**, **Replace query** and **Copy**, as the legacy panel did. Nothing is run. A reply the host marks `requiresHumanReview` is labelled so. A plan the model proposes goes through the module's plan and diff review and the host's approval, never through the editor's Execute.
3. **Conversation.** Kept by the host (`conversationId`), scoped to user, project and agent. The panel shows the conversation, with Clear and Stop (the host has `ask/cancel`).
4. **No engine branches.** The panel is one shared component. What differs per engine (dialect name sent as context, which catalog fields exist) comes from the editor's existing language profile, not from `isPostgres` flags.
5. **Visibility.** The entry is hidden when the user lacks `ai.use`, shown disabled with a reason when AI is off ("AI is not enabled by your administrator") or no assistant is set up for the project (I2).

## 4. Prerequisites that are not built

1. A **page client** for the host routes (`ask`, `ask/cancel`, `conversations`, `providers`, `models/test`). Does not exist.
2. A way for a user or administrator to **set up** the pieces: provider record, key in the vault, model profile, agent profile, data policy, assistant. The routes exist (`/cdeadmin/ai/providers`, `/secrets`); I found no screen for them beyond the AI module's settings spec (`04_ai_05_ai_settings.screen.json`), whose implementation state I have not checked.
3. A **default assistant**. A question needs a project with exactly one assistant, or a named one. A user who opens the SQL Editor on a registered server has no project in the sense the host uses. See question 1.
4. Live proof: the host has only been exercised with fake transports. Nothing here proves a real model call works on this build.

## 5. Retiring the legacy chat

Once section 3 works and has a live proof on the demo: remove `NLQChatPanel.jsx`, the `nlq_chat_stream` route and its tests, and then `pgadmin/llm/` unless something else uses it. `browser/__init__.py` and `sqleditor/__init__.py` import it today, and `llm/reports` has its own report generator; check for other users before deleting. Migrate the legacy preference values (provider, model) to provider records where they map; never copy keys. One commit, dated note, per C5. Gate G-3 records the drop of the inherited chat.

## 6. Questions for the owner

1. **Project for a question.** Which project does an SQL Editor question belong to: the project the open connection is registered in, a per-user personal project created on first use, or one the user picks? Personal and automatic is the least friction; it needs a default assistant and agent profile created for the user (read-only tools, no execution, the safest policy) that an administrator can tighten.
2. **Set-up surface.** Is the AI module's settings screen the one place to configure providers, keys and policies, so the SQL Editor only reports "not set up" and links to it?
3. **Legacy preferences.** Should the inherited chat's stored provider and model settings be migrated into governed provider records, or dropped and set up again?
4. **Order.** Build the page client and the panel first against the demo with a local model (Ollama, no key) as the live proof, then retire the legacy chat. Agreed?

## 7. Tests this needs

- A page-client test against the route test harness (`api` fixture in `test_ai_governance_gateway.py`): question admitted, refusal shown, cancel.
- A component test for the panel: context preview, insert and replace, no execution, hidden without `ai.use`, disabled reasons.
- A lint check that the panel adds no engine branch and no new `Dialogs/` file (existing counts).
- A live check (recorded, not a unit test) with a local model on the demo.
