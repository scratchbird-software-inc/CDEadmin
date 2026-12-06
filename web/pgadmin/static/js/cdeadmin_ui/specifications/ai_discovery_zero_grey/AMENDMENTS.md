# Amendments to the 1.0 package

The 1.0 package was pinned byte for byte. Each change below was made on the owner's authority and is recorded with the
manifest hashes regenerated in the same change. Nothing else in the package changed.

## 2026-12-05: sensitive column rules and the model's result reads

* **Commands (46 -> 50 in the AI Interface catalogue).**
  * `ai.column_rule.set` and `ai.column_rule.remove` (R3, not a task, `CommandRegistry`, permission `ai.admin`): an
    administrator says which columns of a connector's results are sensitive. The host keeps the rules; the page submits them.
  * `ai.result.slice` and `ai.result.statistics` (R1, a task, authority `AIHost`, permission `ai.delegate_read`): a model reads
    rows or statistics of a result its own question made. They are carried only by the host's tool loop and are decided
    from the data policy; the page does not register them.
* **Form** `ai.column_rule` and **screen** `cdeadmin.ai_interface.column_rules` (in the Governance group), using the existing
  Governance plate `svg/13_ai_policy_editor.svg`.
* **Totals.** AI Interface: 27 screens, 24 forms, 50 commands. Package: 65 screens, 54 forms, 100 commands.
* **Behaviour.** A rule names a connector (or `*`) and a column name pattern (`*`, `?`, case-insensitive) and says whether the
  column is sensitive. A column no rule matches is not sensitive. A connector with no rule at all is unclassified: under
  `excluded`, `masked` and `tokenized` handling a model is shown no rows. With rules, `excluded` drops sensitive columns,
  `masked` replaces their values with `[masked]` and `tokenized` with a per-question keyed token. Statistics of a sensitive
  column are refused. See `docs/AI_HOST_AUTHORITY_DESIGN.md`, tenth slice.

## 2026-12-06: the host's Discovery index and the model's Discovery tools

* **Commands (50 -> 52 in the AI Interface catalogue).** `ai.discovery.search` and `ai.discovery.describe` (R1, a task,
  authority `AIHost`, permission `ai.delegate_read`): a model searches, and reads one entry of, the table and column names the
  host indexed from the connectors it may use. They are carried only by the host's tool loop; the page does not register them.
* **Totals.** AI Interface: 27 screens, 24 forms, 52 commands. Package: 65 screens, 54 forms, 102 commands.
* **Behaviour.** The index holds names and types only, never values. An administrator refreshes it per connector; the host reads
  the connector's catalogue with one read-only query chosen by dialect. A model sees only entries of connectors this person
  may use. See `docs/AI_HOST_AUTHORITY_DESIGN.md`, eleventh slice.

## 2026-12-06 (later): the Discovery index screen

* **Command (52 -> 53 in the AI Interface catalogue).** `ai.discovery.refresh` (R1, not a task, `CommandRegistry`, permission `ai.admin`): an administrator has the host read one connector's table and column names for the model's Discovery tools.
* **Form** `ai.discovery_index` and **screen** `cdeadmin.ai_interface.discovery_index` (in the Governance group), using the existing plate `svg/13_ai_policy_editor.svg`.
* **Totals.** AI Interface: 28 screens, 25 forms, 53 commands. Package: 66 screens, 55 forms, 103 commands.
