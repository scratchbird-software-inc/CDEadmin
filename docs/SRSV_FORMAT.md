# SRSV: the ScratchBird Studio save file (specification, draft 1)

Owner direction, 28 December 2026. Status: **specification only; nothing is built.** It is written now so each module's store is designed to fit it. Open decisions are in section 10.

## 1. What it is, and what it is not

* An **SRSV file** is a zip archive with a fixed internal layout. It is a **full save and restore of one project**: each module's data and the general data sit in their own sub-paths.
* It is **not** the Git form. Git holds the individual files that the archive contains (JSON-lines tables and SBN text files), so history and diffs work. The archive is the portable, optionally encrypted package of the same files.
* SBN, SBNA and SBNN files are exchange formats for what a diagram looks like at one point in time. They hold only what is needed to draw. Everything else (task data, bindings, history, settings) is in the store, and therefore in the dump. Diagrams that SBN cannot yet draw are reported to the owner, never stored in the SBN as private extras (`AGENTS.md`).
* It is a **full dump**: nothing else needs to be kept to restore a project. That includes secrets, so they are encrypted (section 6), never omitted and never written as plain text.
* **Restore replaces.** There is no merge. A project may later live in several local stores or in a remote shared database, so the format describes data, not a particular store engine.

## 2. Layout

```
manifest.json                       the index and the checks (section 3)
general/<table>.jsonl               data not owned by a module (settings, connections, people, permissions)
<module>/<table>.jsonl              one file per table of a module, for example project_manager/plan_item.jsonl
<module>/designs/<design-id>/<n>.sbnd   a diagram's saved versions, as the DDN text, beside the tables that list them
<module>/blobs/<sha256>             a binary attachment, named by its content
```

* Module names are those of `docs/MODULE_MAP.md`, in lower case with underscores: `data_engine_manager`, `project_manager`, `analytics`, `design_planning`, `reporting`, `data_developer`, `health_reporter`, `user_dashboard`.
* A table file is **JSON Lines**: one JSON object per row, UTF-8, `\n` line ends, keys in a fixed order, rows sorted by primary key. The same data always gives the same bytes, so a Git diff shows only real changes.
* A value that is not JSON (binary, a large integer, a timestamp) is written in a tagged form fixed by this specification: `{"$bytes":"<base64>"}`, `{"$int":"<decimal>"}`, `{"$time":"<UTC, to the second, Z>"}`, `{"$dec":"<decimal text>"}`. A reader that meets an unknown tag refuses the file.
* A path that leaves the archive (`..`, an absolute path, a drive letter), a duplicate entry, a symbolic link, or a member larger than the manifest says is **refused before anything is written**.
* Entries are written in sorted order with a fixed modification time, so equal data gives an equal archive when it is not encrypted.

## 3. The manifest

`manifest.json` holds: `format` (`srsv`), `format_version` (an integer, the first is 1), `created_at` (UTC), `created_by` (the application and its version), `project` (id and name), `encryption` (section 6, or `none`), and for **each module**: its name, its **schema version**, and for each file its path, row count, byte length and **SHA-256**. A final `manifest_sha256` covers the rest of the manifest. A restore checks every hash and count before it writes, and refuses on the first mismatch, naming the file.

## 4. Module contract

Each module supplies, behind one interface, and the SRSV code knows nothing else about it:

* `export(store) -> tables`: every table the module owns, in dependency order, with its schema version.
* `restore(store, tables)`: empty the module's tables and load the dump, **in one transaction where the store allows it**, so a failed restore leaves the project as it was. Where the store cannot, the restore writes to a new store and switches only after every check passes.
* `migrate(from_version, tables) -> tables`: brings an older dump up to the current schema. A dump **newer** than the running application is refused with the versions named.

Rules: a module exports only what it owns; identifiers (UUIDv7 in the design store, ids in other stores) are kept exactly so references between tables, between modules and from SBN text still resolve; derived data that can be rebuilt (indexes, caches, rendered tiles, result sets of a refresh) is **not** dumped, and the manifest says so per table. Run history, audit entries and version history **are** dumped, since they are the record.

## 5. What is not in the project dump

* The application's own configuration that belongs to the person and not to the project (window layout, colour scheme, recent files).
* Caches and generated artifacts (rendered tiles, query result caches, build output).
* Live state (open connections, running schedules). Schedules are restored **switched off** and the person turns them on.

## 6. Encryption

* **Unencrypted** and **encrypted** archives are both valid. The manifest's `encryption` field is `none` or states the scheme.
* Encrypted: the member files are encrypted individually with **AES-256-GCM**, a fresh random 96-bit nonce per member, the member path and the format version bound in as associated data. The key comes from a **passphrase** through **Argon2id** (parameters and a random 16-byte salt recorded in the manifest, with a lower bound a restore enforces). A wrong passphrase and a tampered file both fail the authentication check and say only that the archive could not be opened; neither is told apart.
* Only `manifest.json`'s `encryption` block and the salt are readable without the key; the table names and row counts are inside the encrypted part, because they describe the project.
* Cipher, parameters and key derivation are standard library primitives, chosen with the project's library-licence rule; nothing is invented. The scheme is versioned (`format_version`), so it can be replaced without breaking older archives.
* **Passwords are not secrets to restore.** A person's login password is never stored: the store holds a **verifier**, the result of a one-way, salted, deliberately slow derivation of the password, and a login compares the result of the same derivation on what was typed. A hash cannot be reversed, so the dump carries the **verifier and its parameters as they are**. The older approach of combining a hash with a database key and a time stamp is a stand-in and is not carried into SRSV.
* **Secrets that must be used again** (tokens, connection credentials, API keys) cannot be hashed, since the application has to send them. They are kept **encrypted at rest** by the credential store and are dumped as their ciphertext **re-encrypted under the archive key**, so an encrypted SRSV restores them. An **unencrypted** archive refuses to include them unless the person says so for that save; the manifest then records that secrets are present.

## 7. Git

Git holds the same files without the zip: the JSON-lines tables and the SBN text, one file per table or diagram version, in the layout above. A project that is kept in Git can be packed into an SRSV and an SRSV can be unpacked into the Git layout; both ways are lossless. Secrets are **not** written to Git: encrypted values stay as ciphertext under a key that is not in the repository, and the module says which fields they are.

## 8. Stores and the future

* A module's exporter and restorer are written against its **store interface**, not against Firebird. When there are several local stores or a remote shared database, a dump taken from one restores into another that has the same schema version.
* The dump is of **one project**. A shared remote store that holds several projects exports only the rows of the chosen project.

## 9. Order of work (when the modules are in place)

1. The container: writer, reader, manifest checks, path safety, deterministic bytes, the tagged value forms. Tests with hostile archives (path escape, duplicate entry, wrong hash, truncated file, newer version).
2. Encryption: key derivation, per-member encryption, wrong passphrase and tamper tests.
3. One module's exporter and restorer (the Project Manager's `work.fdb` is the first candidate), with the test that matters: dump, restore into an empty store, dump again, and the two dumps are identical, and a failed restore leaves the project unchanged.
4. The Git layout, in both directions.
5. The other modules, each with its own round trip.
6. Secrets: the credential store's re-encryption.

## 10. Open decisions

* **Archive compression** (stored, or deflate): affects size and the determinism check.
* **Argon2id parameters** and the lowest values a restore accepts.
* **How secrets are marked** in each store, so the dump knows which fields to re-encrypt; this needs the credential store's design.
* **Whether a restore asks for a typed confirmation** before it replaces, and whether it first writes a safety copy of the current project.
* **Which module's data count as "general"** (connections, people, permissions) versus module-owned.
* **A remote shared store's locking** while a restore replaces a project.
