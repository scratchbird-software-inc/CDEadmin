# The host's MCP client: design note for decision

Status: **deferred by the owner, 6 December 2026. Not to be built now; kept as a possible add-on.**

Owner decision: Studio is a client whose AI uses only the internally registered AI APIs. Database features, including
the ScratchBird Engine's vector index and vector types and other engines' NoSQL and vector plugins, are reached through the engines'
drivers and the connector the AI is given (the ScratchBird Engine's SBsql carries both SQL and NoSQL features), so an MCP client would
duplicate that path with weaker governance. It could be justified later only for an engine that has no driver yet, or for a
service that is not data related; neither justifies it now. Until then `scratchbird_mcp`, `mcp_generic` and
`external_service` connectors stay `unconfigured` ("no adapter is installed") and `ai.mcp.tool.invoke` stays refused. The
text below is the design as proposed, kept for that later add-on; its section 6 questions are unanswered and stay open.

Originally written as the last open item of `docs/AI_HOST_AUTHORITY_DESIGN.md` step 5. It is the host's first outbound
connection to an endpoint a person configures (the model call connects only to a listed provider host).

## 1. What exists and what is missing

* The specification package (`02_AI_CONNECTOR_AUTHORIZATION_EXECUTION_MECHANICS.md` sections 18 and 19, the master
  specification sections 4.5, 4.6 and 29) defines the connector classes `scratchbird_mcp` and `mcp_generic`: a profile with
  `mcpEndpointRef` and `mcpProtocolProfile`, a negotiated protocol version, a cached tool catalogue wrapped in local policy
  metadata, tool schemas treated as untrusted, remote tasks mapped to ScratchBird Studio tasks, and tool identity and version kept.
* The host has the connector service and its ten-method adapter contract (`connectors.py`), the vault (`vault.py`: a lease per
  use, nothing outlives a lock), the hardened transport the model call uses (`bi_jobs/ai/transport.py`: address pinned and
  public unless the administrator listed the host, no redirects, size limit) and the host list (`CDEADMIN_AI_ENABLED`,
  `CDEADMIN_AI_HOSTS`).
* **Missing:** an adapter for `scratchbird_mcp` and `mcp_generic`. Today the host reports those connectors `unconfigured` ("No
  mcp_generic adapter is installed") and `ai.mcp.tool.invoke` is refused. `external_service` is the same case and is out of
  this note.

## 2. Proposal in one paragraph

One host adapter, `McpAdapter`, registered for both classes. It speaks the **current stateless MCP profile over HTTPS** through
the existing hardened transport, to an endpoint taken from an **allow-listed MCP endpoint record** (not from the profile
alone), with the credential leased from the vault per call. Tool calls are **read-class only (R0, R1)** and run through the
same query-style path as everything else: authorization decision with its single-use execution decision, result held as a
handle, rows read only through the row-egress rule, every call an event in the sealed log. A tool's declared risk is
**never trusted**: the host classifies it from an administrator-set tool record. Older MCP profiles are refused until a
compatibility adapter is specified.

## 3. Design

### 3.1 Where a connection may go

* A new record kind `mcp_endpoint` (installation scope, administrator only, like `provider`): `id`, `url` (HTTPS only), `protocolProfile`, `allowPrivate`
  (default false), `maxResponseBytes`, `timeoutSeconds`. The connector profile's `mcpEndpointRef` is `mcp:<id>` and must name
  such a record; a profile cannot carry a URL.
* The call uses `AiTransport` as the model call does: the host name resolves to one address that is checked public (unless
  `allowPrivate`), the connection is pinned to it, redirects are refused, the response is size limited. `CDEADMIN_AI_ENABLED`
  off means no MCP call either. A separate switch from the model host list is **not** proposed; the endpoint records are the list.

### 3.2 Identity and credential

* The connector's `credentialRef` (an MCP connector may hold one; a database connector may not) resolves through the vault as a
  lease for the call and is sent as a bearer token. It is never stored in the connector record, the prepared operation, the
  result or the log. A connector with no credential connects without one.
* The profile's `principalBinding` names the identity the server authenticates, and the enable check keeps its current rule: the identity
  must equal the binding and must not be an interactive session. Authorization discovery and issuer validation (the master
  specification section 29) are part of enable; a server whose issuer does not match the endpoint record is `permission_failed`.

### 3.3 Protocol

* **Stateless request and response only** (the 2026-07-28 profile): the `list tools` and `call tool` methods as single HTTPS POSTs; no
  long-lived session, no sampling, no roots, no server-initiated requests. A server that requires a session, or advertises an
  older profile only, is `version_incompatible` with the reason. The negotiated version is stored on the record.
* Remote tasks (the Tasks extension) are **not** supported in the first version: a call that answers "task" is refused as
  unsupported, never polled. (Mapping to a host task needs the host's task model, which a later slice can add.)

### 3.4 Tool catalogue and risk

* `refresh` (`ai.mcp.tools.refresh`) lists tools and stores them as **external descriptors**: name, version, a digest of the
  input and output schema, and the description **cut and marked untrusted** (a description is never shown to a model as an
  instruction, as the specification already says). The catalogue has a revision and a TTL; a call against a stale catalogue
  is refused.
* **The host decides each tool's risk, never the server.** A tool is callable only if an administrator has set a *tool
  record* for it (connector, name, risk class R0 or R1, and the argument schema the host will validate). An unrecorded tool is listed but is `not callable`. A tool whose
  descriptor digest changed since the record was made is suspended until an administrator confirms it again (a changed
  description or schema is a new tool).
* Arguments are validated against the recorded schema before the call; the response against the recorded output schema after it,
  with a size limit. A response that does not fit is an error, not a result.

### 3.5 How a call is carried out

1. The model (or `ai.mcp.tool.invoke`) names connector and tool. The host loads the tool record; the call is a **prepared
   operation** (`operationKind: 'tool'`, side-effect free by the record's class) with the connector's revision and an expiry.
2. The seventeen-check decision runs at the plan phase, then at execution with its single-use decision, as queries do. R2 and above are not callable in this version.
3. The adapter makes the HTTPS call and returns the response as a **result** (`resultType: 'native'`, classification from the
   endpoint record's `classification`, default `CONFIDENTIAL` since the host cannot see inside it). It becomes a result handle, so a model
   reads it only through the row-egress rule and the data policy, like rows. Without an explicit endpoint classification the
   data policy's ceiling decides whether it is shown at all.
4. Every call and refusal is an event (`mcp.call`: connector, tool, tool record revision, argument digest, bytes, status). Arguments and
   responses are not logged, only digests and sizes.
5. The emergency controls apply as they do to queries: `disable_all` and a revoked credential stop calls, and a forced
   reauthorization closes the adapter.

### 3.6 Not in this version

Writing or acting tools (R2 and above), remote tasks, sampling, roots, server-initiated messages, older MCP profiles, stdio
transport (a local process would be a different trust boundary), and `external_service` (REST).

## 4. What it changes

* **Host:** `mcp_adapter.py` (adapter), `mcp_records.py` (endpoint and tool records, the digest check), `mcp.call` event kind, routes to
  list and save endpoint and tool records (`ai.admin`) and to refresh a catalogue, `ENFORCED_BY` entries for the
  commands that carry a call. The model's tool loop can be offered `ai.mcp.tool.invoke` only with its own tool specification
  and only when the session policy names it.
* **Specification package:** `ai.mcp.tool.invoke` and `ai.mcp.tools.refresh` already exist as page commands. They become
  host-carried (authority `AIHost` for the call), and the amendment adds screens or forms for the endpoint and tool records
  (the MCP connector screen exists; the records do not have one). That is an amendment of the pinned package, as before.
* **Page:** `invokeMCP` stops refusing and asks the host; the connector screens show the host's catalogue and tool records.

## 5. Risks this design is meant to contain

* **Server-side request forgery:** profiles carry no URL; endpoints are administrator records; addresses are pinned and public by default; no redirects.
* **A malicious or compromised server:** it cannot raise a tool's risk, change its schema silently, run a task, or read the vault;
  its output is untrusted data that passes the data policy.
* **Prompt injection through descriptions and results:** descriptions are never instructions; results reach a model only as result handles under the
  egress rule, cut and marked untrusted.
* **Credential exposure:** a lease per call, zeroed after; no credential in any record or log.
* **Cost and runaway:** timeouts, response size, per-question tool-call limits already in the tool loop, and the budget policy's call limits.

## 6. Decisions needed

1. **Transport.** Is HTTPS-only, stateless, no stdio the right first scope, or do you need stdio for local ScratchBird MCP?
2. **Endpoint list.** Administrator `mcp_endpoint` records as the only list (proposed), or reuse `CDEADMIN_AI_HOSTS`?
3. **Risk.** Read tools only (R0, R1) with the host setting each tool's class (proposed), or allow reviewed R2 drafting tools in the first version?
4. **Classification.** Default result classification `CONFIDENTIAL` unless the endpoint record says otherwise (proposed)?
5. **ScratchBird MCP.** Is `scratchbird_mcp` the same adapter with a different endpoint profile (proposed), or does it have mandatory tools and
   a different authorization profile that the specification should state before this is built?
6. **Remote tasks.** Defer (proposed) or required in the first version?
