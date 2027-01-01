# AI on the host, step 4: the model call, connectors, execution and the last authorities

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). **A design note, with the owner's decisions of 4 December 2026 recorded in section 4. No code has been written for it.** It continues `docs/AI_HOST_AUTHORITY_DESIGN.md` (steps 1 to 3 are built and described there), under the owner decisions recorded there: the model call is made from the host, browser-only commands are not AI-eligible, approvals are logged append-only. Facts in section 1 come from reading the code on this date; nothing was run. Where a fact could not be established it says so.*

## 1. What exists today

### In the page

* **Connectors.** `AIConnectorService` and an adapter registry (`ai_interface/AIConnectorRegistry.js`): a profile per connector, a state machine (unconfigured, validating, ready, degraded, error, disabled, revoked), six health dimensions, and `prepare`, `execute`, `cancel`. An adapter is any object with ten methods. **The only concrete adapter in the page is `cdeadmin_capability`**, which exposes the browser's own command registry. There is no database, the ScratchBird Engine, MCP or external-service adapter anywhere; those classes are accepted by the profile contract and have nothing behind them.
* **Models.** The runtime asks a provider adapter to `sanitizeContext`, `registerReadTool`, `registerProposalTool`, `generateResponse`, `validateProposedAction` and `executeApprovedAction` (`ai/AIService.js`). **No model adapter exists in the page either**; adapters are injected by whoever mounts the module, and none is.
* **Credentials.** A connector or model names a `credentialRef` of the form `cde-secret://scheme/id`. The page resolves it through a credential service with one resolver per scheme (`platform/FoundationServices.js`). **I found no resolver registered for any scheme.** So today nothing can authenticate to a model or a database from the AI module.

### On the host

* **A hardened model transport already exists**, built for BI drafting: `bi_jobs/ai/transport.py` (the one place the server opens a connection to a model provider: the address is resolved once and must be public unless the administrator listed the host as private, the connection goes to that address, redirects are not followed, answers are size-limited, no header or body is logged, and the resolver and socket are constructor arguments so tests use a local receiver).
* **Five provider families** with request builders and reply parsers: Anthropic messages, OpenAI chat, OpenAI Responses, Gemini, Ollama (`bi_jobs/ai/families.py`).
* **A host policy** (`bi_jobs/ai/registry.py`, `HostPolicy`): AI is off until the administrator sets `CDEADMIN_BI_AI_ENABLED`; built-in provider hosts are allowed when it is on; any other host (a company gateway, a local model) must be listed in `CDEADMIN_BI_AI_HOSTS`, and only a listed host may resolve to a private address. A provider record holds no key.
* **Keys for BI drafting are given with each request and never stored.** That rule suits a person at a keyboard; it does not suit a stored `credentialRef` and so cannot be reused as it stands.
* **Secrets:** `security/secrets.py` has an endpoint-scoped secret service with registered resolvers and short-lived zeroing leases. `security/service.py` derives isolation keys, and a pool or session key requires a credential reference. `sdk/relational.py` already carries a credential reference and a principal reference on every connector route.
* **Queries:** `sdk/query_guard.py` gives a running query a time limit and cancellation; `sdk/sql_parser.py` reads a SELECT completely or says it cannot (`fidelity: exact`, `lossy` or `none`), which makes it usable as a *read-only* test: only an exactly read SELECT is read-only, anything else is treated as a mutation.
* **Steps 1 to 3** (this package): the catalog, the authorization decision with seventeen checks, approvals, the plan lifecycle, runs, and the append-only event log. **Two authorities are real** (approval validation, plan validation). **Ten are not** and deny: emergency state, model health, connector health, delegation, connector policy, environment policy, database precheck, data egress, budget, backend authorization. **The step validator and the context-revision authority also fail closed.**
* **Emergency control and audit** exist only in the page (`AIEmergencyControlService.js`, `AIAuditService.js`).

## 2. What step 4 must deliver

Each item is a thing the host currently refuses or cannot do. The right-hand column is the host component that would own it.

| Missing | Owner on the host |
| --- | --- |
| The model call | A model gateway built on the existing transport, families and host policy |
| Model credentials, and database credentials for a dedicated AI principal | A host credential resolver for `cde-secret://` references |
| Output admission (claims need evidence, generated changes labelled as drafts, tool calls limited to the allowlist) | The port of the precursor engine, decided in step 1 of the design to be ported in full |
| Connector records, states, health, prepare and execute | A host connector service with a Python adapter contract |
| A real connector for databases | A database adapter over the existing provider and `sdk` plumbing |
| The step validator | `prepare` on the connector, then classification and risk |
| The context revision | A definition (question 4 below) |
| Execution of approved steps | A run executor in the host |
| Emergency state, and its cancellation of live runs | A host emergency record and run registry |
| Eight authorities: model health, connector health, delegation, connector policy, environment policy, database precheck, data egress, budget, backend authorization | Small checks over the above |

## 3. Proposed design

### 3.1 The model gateway

A new module in the package makes the call. It takes the stored model profile (runtime class, endpoint reference, model id, credential reference, approved classification) and the admitted request, and:

1. **Resolves where to call.** The model profile's `endpointRef` names an administrator-defined AI provider record (same shape as the BI records, which hold no key). Reuse the transport, the families and the `HostPolicy` mechanism; give AI **its own switch and host list** (`CDEADMIN_AI_ENABLED`, `CDEADMIN_AI_HOSTS`) so enabling BI drafting never enables this, and the reverse.
2. **Admits the request** before any bytes leave: the data policy against the model profile's approved classification (and `requireLocalForRestricted`, `allowedModelProfileRefs`), the sensitive-data permissions, secrets never in context, and the token budget. This is the `dataEgress` and `budget` authorities, and the port of `buildGovernedModelRequest`.
3. **Resolves the credential** inside the call and never returns it, logs it or puts it in an event.
4. **Admits the response**: the port of `validateAssistantOutput` and `validateToolInvocations` (claims need evidence, generated changes stay drafts, tool calls only from the session's allowlist), recorded as events with the model, a digest of the request and the budget used. Prompts and responses are stored only as the retention policy says.

The model never receives a tool it may not use and never acts: its proposals are data that go through the authorization decision like any other operation.

### 3.2 Credentials

A host resolver for `cde-secret://scheme/id`: one resolver per scheme registered in the process, every resolution authorized for the purpose (`ai_model`, `ai_connector`) and the signed-in user or the connector's principal, returned as a short-lived lease that is closed after use (the existing `SecretLease` behaviour). Which schemes exist and where the values live is question 1.

### 3.3 Connectors

A host connector service ports `AIConnectorService`: the same record and state machine, the same six health dimensions (plus the session-pool dimension for database classes), `prepare` that returns an identified, side-effect-free prepared operation with an expiry, and `execute` that consumes it once. The Python adapter contract has the same ten methods. Locking is real: every record and its pool is shared state under a lock, as the interpreter is free-threaded.

**First pass, by class:**

* `cdeadmin_capability`: **empty on the host for now.** Its commands are the browser's, and decision 3 excludes them. It gains a command only when that command's route enforces a decision.
* `database_provider`: a database adapter over the existing provider plumbing. It authenticates as a **dedicated AI principal**: the connector's `credentialRef` is a database login an administrator created for AI, the adapter refuses a session borrowed from an interactive user (the page's rule: the principal must equal the binding, the session must exist and must not be an interactive one), and pooling uses the isolation key with purpose `session`, which the security service already requires to be bound to a credential reference.
* `scratchbird_sbsql` and `scratchbird_compatibility`: after `database_provider`, on the same adapter shape. ScratchBird history work is deferred by the owner and this does not depend on it.
* `scratchbird_mcp`, `mcp_generic`, `external_service`: **not in this step.** Each opens an outbound connection to an endpoint a person configured, so each needs its own allow-list like the model host list before it is built.

### 3.4 Classification, risk and the step validator

`prepare` on a database connector returns a classification and the host assigns the risk, never the provider's text: a statement the host's own parser reads completely as a single SELECT is `read_only` (risk R1); anything else, including a statement the parser cannot read, is a mutation (risk R4 or higher by statement kind, and DDL R5). A read of a connector with writes disabled stays R1 and is refused if it is not a SELECT. The statement is classified by the parser of the connector's engine (decision 7 in section 4); the generic reader named here is the fallback and the example. The step validator is `prepare` plus these rules plus the effects the plan declared; its answer goes through the step 3 checks unchanged.

### 3.5 Execution

**The host runs the plan.** A run executor takes a run started by the step 3 gate and, for each step in dependency order, asks the authorization decision for an execute-phase decision, consumes it with `assert_execution_decision` immediately before `connector.execute`, observes the result, records the step state itself, honours the tool-call and run-time budgets and cancellation (using the existing query guard), and runs recovery steps by the plan's mapping. Consequences:

* The step 3 routes `runs/<id>/step` and `runs/<id>/finish` **stop being callable by the page**; step state becomes the host's own observation, which closes the gap step 3 left (the page's reports were bounded but not independent).
* "Exactly one execution per action" is enforced by the single-use decision at the point of execution, not by convention.
* A run is a background task owned by the host process; losing the page's connection does not cancel it, and a cancel request or an emergency stop does.

### 3.6 Emergency state and audit

A host emergency record kept as events (`disable_writes`, `disable_all`, and the approval-epoch advance that already exists), derived like approval revocation, read by the `emergencyState` authority on every decision, and wired to a registry of live runs so that `disable_all` cancels them. Audit export (`ai.audit.export`) reads the event log with the existing redaction.

### 3.7 The authorities, one line each

* **emergencyState:** the emergency record. **modelHealth, connectorHealth:** the gateway's and connector's last health with its dimensions, refreshed by a test call. **delegation:** the agent profile and connector pair is allowed for the risk, and no AI principal is delegated R5 or R6. **connectorPolicy:** the connector's policy reference and its write switch. **environmentPolicy:** the environment named by the operation is one the connector is permitted in (production needs its own policy entry). **databasePrecheck:** the principal can see the resource the operation names, checked by the dedicated principal, not the user. **dataEgress, budget:** section 3.1. **backendAuthorization:** the engine accepts the dedicated principal for the exact statement at execute time.

### 3.8 Eligibility

A command becomes AI-eligible (`ENFORCED_BY`) only with its route and a test that the route refuses without a decision: `ai.session.ask` (the gateway), `ai.query.compile`, `ai.query.explain`, `ai.query.execute_read`, `ai.query.execute_mutation`, `ai.plan.validate`, `ai.plan.execute`. Not eligible: every approval and emergency command (human authority), the profile and policy management commands, and `ai.cdeadmin.command.*` and `ai.mcp.*` until something enforces them.

### 3.9 Testing without a network

The transport already takes a resolver and a connector, so tests run a local receiver with a private-address host entry. A fake adapter proves the connector contract; a real embedded Firebird database proves the database adapter and the dedicated-principal rules, as the asset tests already do. A negative test for each eligibility entry.

### 3.10 Order of work inside step 4

1. **4a. Emergency record, run registry and the cheap authorities** (emergency, delegation, connector policy, environment policy, budget). No outside connection.
2. **4b. Credential resolver and the model gateway,** with output admission (the precursor port). Needs questions 1 and 2.
3. **4c. Connector service, the capability adapter (empty) and the database adapter.** Needs questions 3 and 6.
4. **4d. Step validator, context revision and the run executor.** Needs questions 4 and 5. This is the first point at which plan validation can succeed end to end on the host.
5. **4e. Eligibility entries, and the page's cutover** one authority at a time, with the browser services reduced to clients.

## 4. Owner decisions (4 December 2026)

The questions of the first draft are answered as follows; the design above stands with the changes noted.

1. **Credentials are held in the user's private local configuration store, encrypted** (the local configuration database every installation creates), referenced by `cde-secret://` and resolved on the host; the value never leaves the host. The owner prefers this "if possible"; building it is where that is confirmed, and if the store cannot serve a resolver safely the problem comes back here rather than being worked around.
2. **AI provider records and switches are separate from BI's** (`CDEADMIN_AI_ENABLED`, `CDEADMIN_AI_HOSTS`), reusing the existing transport, families and host policy.
3. **First-pass connector classes:** `cdeadmin_capability` (empty) and `database_provider`, then the ScratchBird classes; MCP and external services last.
4. **A context revision** is a digest of the catalog generation of each resource the plan names, from the provider's discovery. Agreed as proposed.
5. **The host executes plan steps itself;** the browser's step and run reports are retired.
6. **The dedicated AI principal and who administers it.** Every user has a local configuration database (normal and Alpha 400 editions), created at installation, and **is automatically its administrator**; so for a single user, the AI login and its credential are set up by that user, and the connector references them. **In a group, the central database holds the credentials in an encrypted area, and the authentication keys are stored there and downloaded locally into temporary tables for quick access during operation. The person who installs the software for the group is its administrator and sets up the group's authentication and authorization. Group work is after Alpha 400** and is not designed or built in step 4: the credential resolver is written against the local store, with the resolver contract (one resolver per scheme) the point at which a group store plugs in later. *Not settled by this answer:* whether ScratchBird Studio may create the database login itself or only reference one the user made; step 4 only references.
7. **Classification is by the engine's own parser.** Each supported engine has its own local parser (used for code suggestions, error highlighting and engine-specific queries), so a statement is classified by the parser of the connector's engine, not only the generic SQL reader assumed in section 3.4. A statement that parser cannot read completely is a mutation and needs approval. *Consequence to check when building 4c:* which engines' parsers can say "this is a read-only statement" today; an engine without that answer treats every statement as a mutation until it has one.
8. **The model makes one generation per turn** in the first version; its proposed tool invocations are validated; a bounded tool loop comes after.
9. **Conversations and results follow as a step 5.**

### 4a. What opening the local store means for the AI host (owner clarification, 4 December 2026)

*At installation the user is prompted for the database encryption key, a user name and a user password. All three are needed to read the database and to use the opened database.* What the code does today (`user_config_db/service.py`, read, not run):

* The **database key** is stretched (PBKDF2) into a key-encryption key that unwraps a random data-encryption key, which is held **in memory only** while the store is unlocked and is zeroed by `lock()`. Anything encrypted in the store is encrypted with that data key; a wrong key is refused.
* The **user name and password** authenticate the user to the opened store; the first user created on an empty store becomes its administrator (the single-user case in decision 6).
* A locked store raises `UserConfigLockedError` for anything that needs the key. (A testing mode unlocks automatically with a fixed key, but only when `PGADMIN_TESTING_MODE` is `1`; the AI host must never depend on it.)

**Owner decisions that follow (4 December 2026), which replace the first reading of this section:**

1. **The AI is its own user of the configuration store.** It is a principal with limited read-only and read-write rights, not the administrator and never SYSDBA. It can advise, use a limited API, or do limited controlled work, **and only while the application has been started and is running** (no AI work outside a running ScratchBird Studio process; nothing is scheduled to run on its own). The same principal flag (`isAIPrincipal`) already makes the human-only actions (approval, validation, starting a run) refuse an AI.
2. **Locking is an option, not a rule.** Whether locking the user's session blocks the AI is a setting. A user may start a process and want the answer on return, so the setting must allow work to continue while locked; the safe default for a run that was not started with that choice is to stop. The choice is made at the start of a run and recorded with it, so nothing needs to be read from the locked store later.
3. **Therefore the AI cannot depend on the user's data key.** The user's key is zeroed on `lock()`. A run that continues while locked needs credentials and a log key of its own. *Design direction, to be settled in 4b where the resolver is built:* when a run starts (the user unlocked), the host derives an **AI session key**, separate from the user's data key, and re-encrypts only the credentials that run's connectors and model reference under it; the AI principal's rights are limited to those. Locking zeroes the user's key; the AI session key lives until the run ends, a time limit, an emergency stop or the application closing, and is never written to disk. A run started without the "continue while locked" choice gets no such key and so stops at the lock. This keeps the AI from reaching anything the user did not hand it for that run.
4. **How the AI principal is modelled** is part of 4b/4c: a user record in the store flagged as an AI principal with an explicit list of what it may read and write, enforced by the host (the embedded database has no separate engine login for it to use). Which store areas it may touch is a policy the user sets; the default is none beyond what a run was given.
5. **The event log is to be encrypted** (owner agreed). Because a run may continue while the user is locked, its log writes cannot use the user's key either; payloads are sealed with the AI session key above while a run is active and the user's key otherwise, with a versioned envelope so earlier entries stay readable and the hash chain is computed over the stored form (so `verify` works while locked). Sequenced with the credential work in 4b: the events written in 4a (the emergency record) hold no secrets and are plain until then. The log stays a separate file.
6. **The lock hook.** `lock()` has no listener today. 4a adds one to the store service so that, on a lock, the host closes what was started without the "continue while locked" choice (connector sessions, pools, credential leases, runs) and leaves the rest running. *Whether the shell's screen lock also locks the store was not established and is not assumed.*

### 4b. Findings from building 4c, first part (4 December 2026)

* **Decision 7 was checked, and the answer is narrower than assumed.** The host has no per-engine grammar parser that can say "this is read-only". What exists is engine-aware lexical framing (comments, strings, quoting per engine, explicitly not full grammar), BI's conservative read-only check, and a SELECT-only reader. The classifier built on them is deliberately conservative: one plain SELECT is a read, everything it cannot read completely is `unknown` or a mutation and needs approval. If you want engine statements recognised as reads beyond a plain SELECT (for example `SHOW`, `EXPLAIN`, a Firebird selectable procedure), each engine needs its own reviewed read-only grammar; that is a per-engine project, not part of 4c.
* **The database adapter needs three answers before it is built** (see the progress entry for step 4c in `docs/AI_HOST_AUTHORITY_DESIGN.md`): (1) does the user register a dedicated endpoint for the AI principal, named by the connector's `connectionProfileRef`; (2) how does an endpoint's credential reference reach a `cde-secret://ai/...` credential in the vault; (3) can sessions start an engine-enforced read-only transaction per engine, and if not, may the providers be extended to.

### 4c. Owner answers to the database adapter questions (4 December 2026)

1. **Connections belong to the Data Manager.** All database connections (except the local store) are defined there, and once defined they are available to other modules and tools. A connection has a start-up option: *no connection*, *autoconnect (saved credentials)*, *autoconnect (prompt for credentials)*, *on demand (saved credentials)* or *on demand (prompt)*. **On demand means the connection may be disconnected but a tool is configured to use it, so it may be started for that tool to do its job.** The AI is such a tool. So the AI connector does not own an endpoint: its `connectionProfileRef` names a Data Manager connection, and the AI is one of the tools that connection is configured for. *Not established:* these start-up options were not found anywhere in the backend or the page code searched (a search for autoconnect and on-demand found nothing), so they are taken from the owner's description and the adapter must read them from wherever the Data Manager keeps them when it is built.
2. **How the connection's credential reaches the adapter: options, with a recommendation** (the owner asked for options).
   * **A. The adapter uses the Data Manager connection's own credential path (recommended).** The connection already has its credential handling: today an endpoint registers a secret reference bound to a resolver and a purpose (`connect`, `administer`, `provider_tool`) and the endpoint machinery resolves it. The AI becomes one more allowed tool/purpose on the connection (a per-connection "AI may use this" switch) and opens **its own session** on that connection's definition, never the user's open session, even when the user's tool is connected. The dedicated AI login is simply a connection whose login is the AI login, defined by the user in the Data Manager. One place holds credentials, the connection's start-up option is honoured, and nothing is copied. *(The sentence that followed here, about resolving the connection's credential into the run's grant, is withdrawn: see the correction below.)*
   * **B. Copy the login into the AI vault as `cde-secret://ai/...`.** Self-contained and already built, but it duplicates a credential in two places (two places to rotate, and a copy that drifts), and it bypasses the connection's own start-up option and audit. Not recommended except as a stopgap.
   * **C. Let a Data Manager connection point its credential at a vault secret (a resolver for `cde-secret://ai/...` registered with the endpoint secret service).** Keeps the AI login apart from the person's own saved passwords while still defining the connection in one place. Needs the Data Manager to offer "stored AI credential" as a credential source. Worth doing later if you want AI logins visibly separate; A does not prevent it.
   * **How the start-up options apply to the AI** (with A): *no connection*: the AI cannot use it. *On demand (saved credentials)*: the AI may start it for its job, and may continue while locked through the run's grant. *Autoconnect (saved credentials)*: usable; the AI still opens its own session. *Prompt* options (either kind): usable only when the user is present at the start of the run; the user types the credential into the connection, not into the AI, and a run that was not started with the user present cannot use the connection. A connection the user has not configured for the AI is never used.
3. **Read-only enforcement: the providers will be extended.** Owner: yes. *(Superseded on 4 December 2026: see the owner decision that the account is the only access boundary.)* Each engine's own mechanism is to be confirmed against the pinned provider version when built; the usual ones are a read-only transaction or session setting (PostgreSQL family, MySQL family, Firebird), opening the file read-only (SQLite, DuckDB). Reads classified `read_only` run inside such a session; if an engine has no such mechanism the AI treats every statement on it as a mutation until it has one.

**Owner clarification on connection access (4 December 2026), which settles option A:**

* **A tool uses only the connections the user gives it.** The user chooses, per tool, which Data Manager connections that tool may use. A tool **cannot connect to a connection it was not specifically given, and cannot create a connection.** For the AI this means: the connector's `connectionProfileRef` must be on the AI's list of permitted connections or enabling is refused; no AI route, adapter or plan step can register, edit or delete a connection; and a connection the user removes from the list stops working for the AI at once (checked at every session open, not only at enable).
* **A disconnected connection may be started by the tool** if the connection is allowed to autoconnect and has credentials (the on-demand and autoconnect options above); otherwise the AI does not start it.
* **The AI's rights are the rights of the account the connection logs in with.** The user may define two or more connections to the same database, one with their full access and another with limited access, and give the AI only the limited one. The host therefore treats the account as the real boundary and adds its own layers on top (classification, a read-only session, approvals) but never relies on them to grant more than the account has. *(Superseded: the tool does not check which account the connection uses; see the clarification below.)*
* **Where the list lives.** The per-tool access list belongs to the Data Manager (it is generic to every tool). No such list was found in the code. Until the Data Manager provides one, the AI host keeps its own list as an AI item of the user's configuration store (encrypted, per user), edited only by the signed-in user through a route that is not available to the AI principal, and the adapter reads it through a single function so the Data Manager's list can replace it without changing the adapter.

**Correction (owner, 4 December 2026): the credentials belong to the connection, not the AI. The AI holds no credentials except what its own model API key needs.**

* **The AI never receives, resolves, copies or holds a database credential.** It asks the connection's owner (the Data Manager's connection service) for a session on a connection it was given; the connection service resolves its own credential, prompts the user if the connection is a prompt kind, and hands back a session, never a secret. This withdraws two earlier ideas: copying the connection's credential into a run's grant, and a database connector's `credentialRef` pointing at an AI vault secret.
* **What the AI's vault and grants hold is now only:** the model provider's API key, an API key an external service connector (MCP or REST) needs, and the key that seals the AI event log. Nothing a database login could be recovered from.
* **A run that continues while locked and a database:** the AI cannot keep a credential through a lock, so it keeps only what the connection service keeps. A session the connection service already holds open stays usable; **opening a new session after the lock needs the connection's credential, which the locked store will not give, so it fails closed** (and a prompt connection cannot be reopened with nobody there). The honest limit of "start a process and read the answer on return" for database work is therefore: the connection must already be connected, or its credential available without the user, when the lock happens. Which of the connection service's pooled sessions survive a lock was not established and must be checked when the adapter is built.
* **The connector profile contract changes:** a database connector no longer needs `credentialRef` (it needs `providerId` and `connectionProfileRef`). Both validators (the host's `_connector` and the page's `createAIConnectorProfile`) currently require a credential for the database classes and must be relaxed together; `principalBinding` stays only as the name of this use of the connection; it is not compared with a login.
* **Where the AI's session comes from changes the adapter's first job:** read the connection's definition and its start-up option from the Data Manager, check the connection is on the AI's permitted list, ask the connection service for a session, and verify only that it holds a session of its own, never the user's open session.

**What the code shows about connections (read, not run, 4 December 2026).** The owner said the Data Manager holds all connection information in the local configuration store. In the code:

* **Registrations** are `EndpointProfile` records (with routes, a verified runtime identity and a generation), mirrored into the encrypted store (`UCFG_CONNECTIONS`, one encrypted parameter blob per connection). A user's live connection opens through `EndpointService.workspace(server)`, which returns the `EndpointContext` and the endpoint payload that `StudioService.open_session` needs.
* **Saved credentials** are encrypted by `endpoints/credential_storage.py` with the master-password crypt key, and resolved for a connection through the endpoint secret service (a `SecretReference` with a resolver and an allowed purpose). This is a second key path beside the configuration store's data key; which one a given credential actually uses was not established and matters for the "locked" cases below.
* **A precedent already exists for a tool using a connection unattended: the delegation.** The report scheduler, BI alerts and embeds each create a *delegation*: a revocable, expiring record bound to one endpoint route and to the endpoint's generation (if the connection changes, the delegation stops working), which **captures the owner's credentials into a host-held "worker envelope"**. A worker never sees the secret; it is handed a reference that resolves through the endpoint secret service for the purpose `connect` only, as the principal `worker:<id>`, and the context it runs under carries a chosen permission set (`network`, `secret_read`, `data_read`, `execute`, ...). A monitoring grant does the same for collectors with volatile, scope-bound credentials. This is the same shape as "the user chooses which connections a tool may use, and a tool cannot use another or create one".
* **The permission set is coarse:** `execute` covers every statement; there is no separate write permission to withhold. So read-only cannot be enforced by the context's permissions; it needs the session-level read-only mode the owner approved for the providers, and the account's own rights remain the real boundary.
* **Not found:** the five start-up options (no connection, autoconnect, on demand, saved or prompted credentials) and a per-tool connection access list.

**Decision needed from the owner (it changes how the adapter gets a session):**

* **X. An "AI delegation", following the existing pattern (recommended).** In the Data Manager the user gives the AI access to a chosen connection: a revocable, expiring record bound to that connection's route and generation, with the connection's credential held in the delegation's envelope by the host, never visible to the AI code, and usable for the purpose `connect` only. It works for "start a process and read the answer on return", including while locked, for as long as the delegation lasts; the user can revoke it at once; the AI cannot create or change a connection or use one without a delegation. Prompt-credential connections get a delegation only if the user types the credential when granting it. Cost: it is a *copy* held by the delegation, which is how the scheduler and alerts already work; it is not the AI's credential, but it is not literally "only the connection's".
* **Y. Live use, no copy.** Each time the AI needs a session the connection service resolves the connection's saved credential from the store as it does for any tool. Nothing is copied, but it works only while the store is unlocked: a run cannot open a session after a lock, and cannot outlive the user's presence. This is the literal reading of "the credentials belong to the connection" and the limit stated in the correction above.
* **My recommendation is X for runs that must continue while locked, and Y as the default for everything else**, so a connection used live never leaves a copy, and the user opts in to a delegation only for connections and times they want the AI to keep working unattended.

**Owner decision (4 December 2026): the account is the only access boundary. This supersedes answer 3 above and the read-only-session idea.**

* **A tool's access to a connection is exactly the access of the account the connection logs in with.** A connection that logs in as a superuser gives the tool superuser access to that server or database; a connection that logs in as a limited user constrains the tool to that user's limits. **The limits live on the server and the database, not in the tool or in the project.** The user controls what the AI can do by choosing which connection (which account) to give it, as the owner described, and may define a full-access and a limited connection to the same database.
* **So no read-only session mode is to be added to the providers for the AI**, and the host must not present a classification or a session setting as an access limit. The earlier decision to extend the providers for read-only sessions is not carried out for this purpose, and "an engine with no read-only mechanism treats every statement as a mutation" is withdrawn as an access rule.
* **What the host's classification is for, then:** only to decide **how much human approval a statement needs** (the AI governance the product adds: a plain read can run on the AI's authority within the session; a mutation or a statement the host cannot read completely needs a person's approval, and structural, security or every-row statements need a stronger one). It restricts nothing the account could do; it asks a person before the AI does it. A plain SELECT that calls a function which writes will therefore run without an approval, with whatever rights the account has. That is the consequence of "the limits are on the account", and it is why the choice of account matters.
* **No account display or lookup is added.** (An earlier suggestion to show which account a connection uses and whether it is a superuser is withdrawn: the owner's clarification of 4 December 2026 is that each engine has its own way to say who is logged in, the tool does not need to know, and the Data Manager and the user know which connections a tool was given.)
* **Unchanged:** the AI gets only connections it was given, never creates one, and its sessions are its own, never the user's open session.
* **Still open:** the choice between **X** (an AI delegation holding the connection's credential for unattended work) and **Y** (live use with no copy), above.

**Owner clarification (4 December 2026): the tool does not need to know the account.** Each engine has its own way of reporting the logged-in user, and the tool need not know it: if its connection is able to do a task, the tool can do that task. The Data Manager and the user know which connections a tool has access to. So the AI host does **not** read, report or compare the connection's login anywhere, and the database adapter's identity is only that it holds a session of its own.

## 5. Risks

* **The largest unknown is question 4.** Without a definition, plan validation stays `stale` however much else is built.
* **The page and the host disagree about some contracts** (an unknown token estimate, noted in step 3). Each cutover must keep a list of such differences and test both sides.
* **Outbound connections are a security surface.** Keeping AI's switch and host list separate from BI's, refusing redirects and private addresses by default, and logging no header or body are the controls; the connector classes that open arbitrary endpoints are deliberately last.
* **Size.** This is several times the size of steps 1 to 3. The order in 3.10 lets each part be built, tested and committed alone, and the host stays fail-closed until the end.
