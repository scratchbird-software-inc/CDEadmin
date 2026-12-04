# AI approval and authorization: moving the decisions to the host

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). **A design, with the owner's decisions of 4 December 2026 recorded in section 5. No code has been changed.** It follows `docs/EC3_AUDIT.md` item A1 and the owner's direction of 4 December 2026 that calculations and decisions stay in the host (`docs/ENGINEERING_CONSTRAINTS.md` EC-3). Facts below come from reading the code on this date; nothing was run.*

## 1. What exists today

There is **no host-side AI code**: nothing under `web/pgadmin/cdeadmin` handles AI sessions, plans, approvals or AI-eligible commands. Two browser modules do everything, in memory:

| Module | Id | Role | Size | State |
| --- | --- | --- | --- | --- |
| `modules/ai` | `cdeadmin.ai` | The **precursor** governed assistant: `AIEngine` (six checks), `AIService` (sessions, plan validation, approval records, plan execution) | about 900 lines | Every command it registers has `aiEligible: false` |
| `modules/ai_interface` | `cdeadmin.ai_interface` | The **current** AI interface: `AIApprovalService`, `AIAuthorizationService`, `AIPlanExecutionService` (about 665 lines together) and the profile, policy, connector, audit and emergency-control services | much larger | Its commands are AI-eligible per the catalog; the precursor is carried over by `AICompatibilityMigrationService` in the mode `explicit-preserve-source` |

The first finding changes the plan in the audit: **the decisions that matter live in `ai_interface`, and `ai` is the thing being migrated away from.** Porting `AIEngine` alone would move the precursor's checks and leave the current module's authority in the browser.

## 2. The decisions that must be the host's

Each is a decision about what an AI may do. A browser the user controls can be changed to return any answer, so the host has to hold them.

1. **Which commands an AI may run.** Today a flag on each command in the browser's `CommandRegistry` (`aiEligible`). *Owner decision, 4 December 2026:* the host keeps the list of AI-eligible command ids; it refuses a plan or an approval that names a command not on it. The browser still runs commands through its registry; it can only narrow what the host allows.
2. **Authorization of an AI operation** (`AIAuthorizationService.evaluate`): the user's permissions; the agent, model, connector, tool, data, budget and approval profiles; and the external authorities, recorded as an ordered trace of named checks. A short-lived execution decision (30 seconds by default, 300 at most) is issued only if every check passes and is bound to the command and its normalised arguments.
3. **Approval** (`AIApprovalService`): a risk class decides who may approve (permission per class, for example `ai.approve_high_risk`); the policy decides the method (typed confirmation, dual approval, or dual-or-typed); the approval is bound to the plan id, revision, target revision, steps, connector, principal, resources, environment and risk class, and is invalidated when any of them changes or the approval epoch moves. The approver must be the authenticated user, not a name the page sends.
4. **Plan validity and execution gating** (`AIPlanExecutionService`, and `validatePlanForExecution` in the precursor): step limit, stale target revision, every action approved at the current revision, dependency order with cycle detection, and exactly one execution per action.
5. **What goes to a model and what comes back** (precursor `buildGovernedModelRequest`, `validateAssistantOutput`, `validateToolInvocations`): the sensitive-data permissions, secrets never in context, tool calls limited to the session's allowlist, generated changes labelled draft. These are admission rules on data that crosses the host boundary, so the host applies them before a request leaves and before a response is accepted.

## 3. Proposed host design

A new package named `ai_governance` under the host's `cdeadmin` package (it does not exist yet), plain typed Python so it compiles with Cython, with locks (`threading`) around shared state because the interpreter is free-threaded.

* `catalog.py`: the AI-eligible command list, risk class per command and the required permission, as reviewed data (one source; replaces the flag as an authority).
* `contracts.py`: validation of the AI asset kinds (`AIApprovalPolicy`, `AIToolPolicy` and the others) and of plans, with the rule that credential-like keys are refused. A port of `AIAssetContracts.js`, `AILifecycleContracts.js` and, only as far as the migration needs, `ai/contracts.js`.
* `authorization.py`: `evaluate(user, operation, profiles)` returning the trace and, if allowed, an execution decision. Decision ids are UUIDv7. The decision, not the page's say-so, is what the host checks.
* `approvals.py`: issue, get, validate, coverage and invalidate. Approval evidence is stored per user in the shell store (the same store as the attention feed), recorded with the authenticated user, never with an actor the page supplies.
* `plans.py`: plan validation and execution order.
* `admission.py`: the model-request and model-output checks of section 2.5.
* `routes.py`: `POST /cdeadmin/ai/authorize`, `/approve`, `/plan/validate`, `/plan/execute-check`, `/request/admit`, `/output/admit`, all requiring a signed-in user and the matching permission. Each returns the decision and its trace for display.

**The page keeps:** drawing the workspace, collecting the typed confirmation, holding the draft being edited, and running the command through its registry *after* the host has allowed it. The browser services become thin clients of these routes, as the dashboard did.

**Enforcement at the end of the chain.** An execution decision is only useful if the thing that finally runs the command refuses without it. For commands that call the host, the route behind the command must accept an `ai_decision` id and check it with `authorization.py`. For commands that only change browser state, there is nothing the host can enforce, and the design must say so rather than imply otherwise (see question 3).

## 4. Tests this design needs

Host unit tests for every rule above (stale revision, approver not the user, approval invalidated by plan change, expired decision, command not on the list, dual approval with one approver, cycle in the plan); a Flask route test per endpoint; the existing Jest specs for these services rewritten around the routes (`AIEngine.spec.js`, `AIService.spec.js`, `AIPlanLifecycle.spec.js`, `AIAuthorizationService.spec.js`, `AIApprovalService` coverage in `AIInterfaceModule.spec.jsx`, about 1,400 lines in all); and a negative test that a modified page cannot widen eligibility.

## 5. Owner decisions (4 December 2026)

1. **Precursor: port all of it.** The precursor `ai` module's `AIEngine` and contracts move to the host in full, not only what the migration reads.
2. **Approvals: the local datastore, append-only, for logging.** Approval evidence and decisions are appended to the local data store and never rewritten; invalidation is a new record. (Which local store is to be fixed at implementation; the local application files are Firebird databases, so it is expected to be one of those, not the shell key-value store the first draft named.)
3. **Browser-only commands: do not list them.** A command that changes only browser state, where the host cannot enforce a decision, is not AI-eligible. The host's catalog lists only commands whose effect passes through a host route.
4. **The model call is made from the host.** The connector adapters and the model credentials move to the host, so model secrets never reach the page, and request and response admission (section 2.5) is enforced where the call happens rather than advised.
5. **Order agreed:** catalog and authorization first, then approvals, then plan execution, then model admission. Porting the precursor (decision 1) follows the same order where its checks overlap.

**Consequences to carry into the build:** decision 4 makes the connector registry (`AIConnectorRegistry.js`) and the model profile resolver host work as well, which this document does not yet size; the first implementation step should list them. Decision 3 means the eligible catalog must be built by checking each candidate command's route, not by copying the browser's flags.

## 5a. Progress

**Step 1, catalog and authorization: built on 4 December 2026 (host side only; the page is not switched over).**

* The host package is `web/pgadmin/cdeadmin/ai_governance/`: `catalog.py` (the specification's 46 AI Interface commands, each with its risk, permission and exposure; a command is eligible only when `ENFORCED_BY` names the host route that enforces it), `authorization.py` (the seventeen checks in the page's order, the trace, the single-use execution decision, the decision log), `profiles.py` (the seven profiles read from the user's stored project assets and checked by the existing `workspace/ai_interface_assets.py` validators) and `routes.py` (`POST /cdeadmin/ai/authorize`, registered with the other workspace routes).
* **Nothing is eligible yet.** `ENFORCED_BY` is empty because no host route enforces an AI command yet; each later step adds the commands whose route it builds. So the host currently denies every AI operation at the tool exposure check, which is the intended failing-closed state.
* **The twelve external authorities** (emergency state, model health, connector health, delegation, connector policy, environment policy, database precheck, data egress, budget, plan validation, approval validation, backend authorization) **deny until supplied**. Each is wired in by the step that builds what it consults.
* **The decision log was in memory and bounded** in step 1; step 2 keeps it in the append-only event log (below).
* **The page still decides.** `AIAuthorizationService` in the browser is unchanged. Switching it to call the route now would deny every AI operation (the authorities above do not exist yet), so the cutover is done per authority as each is built. Until then the browser's decision is not authoritative and the document does not claim it is.
* **Tests:** `tools/tests/test_ai_governance_authorization.py` (35): the catalog rules, every check and its denial, authority shape and fail-closed defaults, the single-use decision (another user, command, arguments, expiry, concurrent use), the route (profiles loaded by the host, forged page input ignored, missing profile, bad body).
* **Differences from the page's rule, on purpose:** "registered, visible and enabled" is "in the host catalog and the user holds its permission"; the user's permissions and the profiles come from the host; a decision is bound to the user.

**Step 2, approvals: built on 4 December 2026 (host side only; the page is not switched over).**

* **The append-only event log** (`events.py`): one table, `ai_event`, in a local Firebird file `ai.fdb` beside the design store (override with `CDEADMIN_AI_STORE_PATH`), chosen over adding tables to `work.fdb` so audit evidence is kept, backed up and retained apart from operational data. The database itself refuses any `UPDATE` or `DELETE` (triggers raise an exception), and every entry carries the hash of the one before it, so a row written behind the application's back is found by `verify`. Entries: `approval.issued`, `approval.invalidated`, `approval.epoch_advanced`, `authorization.decision`. It refuses raw credential keys. The step 1 decision log is now kept here (`StoredDecisionLog`), which settles the interim note above.
* **Approvals** (`approvals.py`), a port of `AIApprovalService`: issue, get, validate, coverage, invalidate. The plan and the approval policy are read by the host from stored assets; the approver is the signed-in user, who must hold the permission of the risk class (`ai.delegate_write`, `ai.approve_high_risk`, `ai.approve_production`, else `ai.delegate_draft`) and must not be an AI principal. An approval is bound to the plan id, revision and reviewed-content hash, the steps, connector, principal, resources, environment and risk class; whether it is revoked is derived from the log (an invalidation event, or the approval epoch having moved), never stored as a flag.
* **It is the `approvalValidation` authority of step 1.** The operation names a plan and a step and carries approval *ids*; the host looks each id up in its log and ignores any evidence the page describes. The rule (one approval, two distinct approvers, or typed-or-dual) decides coverage. This is the first of the twelve authorities that exists, so an R4 mutation now reaches and passes the approval check when a current stored approval covers its exact step (the other eleven still deny in production).
* **Routes:** `POST /cdeadmin/ai/approvals` (issue), `GET /cdeadmin/ai/approvals/<id>`, `POST /cdeadmin/ai/approvals/invalidate` (`ai.admin`; by plan, by ids, or `all` to advance the epoch).
* **Correction to the plan for this step.** An approval is a human authority action, so **no approval command is listed as AI-eligible** (`ai.plan.approve` is not a task, so its exposure is `hidden`, and `ENFORCED_BY` stays empty). The earlier note that this step would make it the first eligible command was wrong.
* **Tests:** `tools/tests/test_ai_governance_approvals.py` (the log's chain, the database refusing change and removal, tamper detection, concurrent appends, every issue refusal, validation staleness, invalidation, epoch, dual approval, the authority, and the routes end to end including a forged-evidence attempt).
* **Not done:** the page's `AIApprovalService` is unchanged and still not authoritative. The host plan validator in `workspace/ai_interface_assets.py` checks less than the page's (no dependencies, expected effects, recovery or budgets), so the plan checks of step 3 must bring it up to the page's contract before plan execution is switched over.

## 6. What this design does not do

It does not change what the AI features are, add providers, or define the model-connector protocol. It does not claim that moving a check to the host protects a command that never calls the host.
