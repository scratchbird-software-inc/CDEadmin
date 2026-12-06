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
