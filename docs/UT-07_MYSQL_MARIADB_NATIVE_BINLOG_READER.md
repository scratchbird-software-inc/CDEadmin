# UT-07: MySQL and MariaDB binary-log reader, native and clean-room

Status: library and verification suite done (12 Dec 2026). Provider wiring is the open part (section 7).
Parent: `docs/DATA_ENGINE_UTILITY_AUDIT.md` section 7. Owner decision 1 (clean room, GPL tools).

## 1. Purpose and clean-room rule

Replace the external `mysqlbinlog` and `mariadb-binlog` programs in the four places the product runs them:

| Use today | Native replacement |
|---|---|
| Retrieve closed logs (`--read-from-remote-server --raw`) | `binlog_stream.dump_closed_log` |
| Continuous receiver (`--stop-never`) | `binlog_stream.BinlogReceiver` (own thread) |
| Verify and parse an archive (`--verify-binlog-checksum --short-form`) | `binlog_format.verify_stream`, `read_events` |
| Decode for replay (`--start-position`, `--stop-position`, `--exclude-gtids`, piped to the `mysql` client) | `binlog_replay.Replayer`, run through the connector |
| Read the starting GTID set (`Previous-GTIDs`) | `binlog_format.decode_previous_gtids` |

**Clean-room rule.** The vendor programs are GPL. Their source was not read, copied or paraphrased. Inputs: the public MySQL and MariaDB manuals (event types, `COM_BINLOG_DUMP`, `COM_BINLOG_DUMP_GTID`, the `BINLOG` statement, `SHOW BINLOG EVENTS`), the behaviour of the live servers (`sr-live-mysql` 9.7.0, `sr-live-mariadb` 12.2.2) and the bytes they write. Where the manuals are silent, the layout was read from live bytes and is checked by the corpus tests (section 3, G11): a decoder must consume a status block exactly.

## 2. Modules

- `providers/mysql_family/binlog_format.py`: event framing, CRC-32, format description, payload decoders, GTID sets. No I/O.
- `providers/mysql_family/binlog_stream.py`: replication protocol client. Commands are sent on the authenticated socket of the pure-Python MySQL connector (authentication, TLS and compression stay the connector's). One connection per dump; `BinlogStream.abort()` shuts the socket down to wake a reader blocked in another thread.
- `providers/mysql_family/binlog_replay.py`: events to statements. Row events are not decoded; `TABLE_MAP` plus `ROWS` go to the server in `BINLOG '<base64>'`, the statement that exists for it.

## 3. Goals (pass/fail), suite `tools/tests/test_mysql_binlog_reader.py` (40 tests)

| ID | Goal | Evidence |
|---|---|---|
| G1 | A closed log retrieved over the protocol is byte-identical to the server's file and equals the `SHOW BINARY LOGS` size | Live, both engines, file read from the container |
| G2 | Every event's position and end position equal `SHOW BINLOG EVENTS`; type codes agree with the server's names | Live, both |
| G3 | Corruption is refused: flipped byte, truncation, wrong magic, missing format description; checksum on and off | Synthetic and live |
| G4 | Payload decoders: query status variables, MySQL and MariaDB GTID, `PREVIOUS_GTIDS`, MariaDB GTID list, XID, table map; GTID set parsing | Unit and live against `@@gtid_executed`, `@@gtid_binlog_pos` |
| G5 | Row-format replay of a workload (inserts, update, delete, blobs, `-0.0`, fractional seconds, supplementary-plane text, a multi-statement transaction, a procedure) into a separate server reproduces the table exactly (row count and per-row CRC sum) | Live, both |
| G6 | Statement-format replay (user variables, `RAND()`, `NOW(6)`, `UUID()`, `AUTO_INCREMENT`) reproduces the table | Live, both |
| G7 | `stop_position` ends before the group at that position; `exclude_gtids` (MySQL) and `exclude_mariadb` (MariaDB) drop whole groups | Live, both |
| G8 | Events that cannot be replayed exactly raise `ReplayUnsupported`: incident, XA prepare, statement-format LOAD DATA, tagged GTID, MariaDB compressed events; a table map with no rows event is a format error | Synthetic |
| G9 | The continuous receiver runs on its own thread, writes files identical to the server's, stops promptly on `stop()` | Live, both |
| G10 | Server errors surface with their native code; no subprocess in the product path (guard test) and none in the source | Live and source |
| G11 | Every query, GTID, table-map and rows event of a real log decodes; checksum-off logs (live, toggled on the disposable targets) decode; MariaDB collations that cannot be named are counted, not hidden | Live |

## 4. Behaviour definitions

- **Dump.** The session sets `@master_binlog_checksum` (and for MariaDB `@mariadb_slave_capability=4`; the dump flag `BINLOG_SEND_ANNOTATE_ROWS_EVENT` asks for `ANNOTATE_ROWS`, which the file holds). The server opens the stream with an artificial `ROTATE` (timestamp 0, flag `0x20`) naming the file, then the real events. The next artificial `ROTATE` means the file is complete; it is not written. The file is the 4-byte magic plus the events as received. `non_block` ends the stream at the end of the last log.
- **Format description.** Version 4, 19-byte headers. For server version 5.6.1 and later the event ends with an algorithm byte and a four-byte footer, also when the algorithm is off (observed on both servers). CRC-32 covers the event without the footer.
- **Replay selection.** `start_position` applies to the first file (must be an event boundary; the format description is always read). `stop_position` applies to the last file: the first event that starts at or after it ends the replay. Pass the position of the next group's GTID event for a group-boundary stop.
- **Groups.** MySQL: `SET @@SESSION.GTID_NEXT='uuid:n'` before the group, `AUTOMATIC` after it. Anonymous groups emit nothing by default. MariaDB: `gtid_domain_id`, `server_id`, `gtid_seq_no` are set per group.
- **Query events** replay as `SET TIMESTAMP` (with microseconds where the event has them), character set and collation, `sql_mode`, `foreign_key_checks`, `unique_checks`, `auto_increment_*`, time zone, `USE` (not for `CREATE`/`DROP DATABASE`, whose database may not exist), then the statement text as bytes.
- **Session collations.** MySQL accepts collation ids in the session variables. MariaDB needs names; `fetch_collations` reads them from the target. MariaDB 12 lists its UCA-14.0.0 collations (the default `utf8mb4_uca1400_ai_ci`, id 2304) without an id in `information_schema.COLLATIONS`, so those ids cannot be named. The default is to refuse; `unresolved_collations='target_default'` leaves the target's defaults and records every such id in `unresolved_collation_ids` for the receipt.
- **Transaction payloads** (MySQL `TRANSACTION_PAYLOAD`, zstd) are decompressed in process (`compression.zstd`) and their inner events replayed. Verified live at the decode level (G11: a compressed transaction on the disposable target expands to its table maps, rows events and XID, and replays as two `BINLOG` statements); the replay execution itself is covered through the uncompressed path.

## 5. Known limits (declared, not hidden)

1. **Tagged GTIDs and tagged `PREVIOUS_GTIDS`** (MySQL 8.4 and later, `GTID_TAGGED_LOG_EVENT`): their layout is not in the public manual. The reader refuses them; nothing is guessed. A tagged log needs the layout from the owner or the manual before support.
2. **Statement-format LOAD DATA, incidents, XA, MariaDB compressed events**: refused with the event position.
3. **MariaDB collation ids for UCA-14.0.0** (section 4).
4. **Authentication.** The connection is the pure-Python connector's: accounts that need an authentication plugin it lacks (for example MariaDB `ed25519`) are refused at connect, with the connector's error.
5. Row images are not decoded to values (the server applies them through `BINLOG`). A row viewer would need a table-map-driven value decoder.
6. `SET @@session.server_id` on MariaDB targets needs the privilege; replay of MariaDB groups changes the session server id as `mysqlbinlog` output does.
7. Status variable 21 (MySQL) and 131 (MariaDB character-set map) have their sizes from live bytes; the corpus test is the guard.

## 6. Test fixtures

Sources: `sr-live-mysql`, `sr-live-mariadb`. Targets (disposable, started with the `docker run` lines in the test module's docstring): MySQL 9.7.0 on 56010 (GTID on), MariaDB 12.2.2 on 56011. The vendor tools were not used as oracles: the server file and `SHOW BINLOG EVENTS` are the oracles.

## 7. Wiring (done 12 Dec 2026, except where noted)

`providers/mysql_family/binlog_native.py` adapts the library to the job and receipt contracts. A run returns the vendor tool's result shape (`return_code`, `stderr`, `process_observation`, `control`, `native_diagnostics`). The executable identity is the SHA-256 of `binlog_format`, `binlog_stream`, `binlog_replay` and `binlog_native`, with the version the vendor program reported (`9.7.0`, `12.2.2-MariaDB`). `process_observation.cleanup_confirmed` is true once the worker thread is joined and its connection closed. Cancellation shuts the socket down, which wakes a blocked read.

| Job | Before | Now |
| --- | --- | --- |
| MySQL raw and MariaDB archive (`ArchiveTransport.execute`) | `--raw` retrieval per log, then one ordered `--short-form` parse | `dump_closed_log` per log (byte-identical to the server file, length checked), then one ordered `verify_files` pass |
| Continuous receiver and its seal (`ReceiverTransport.execute`, `seal_received`) | `--stop-never` child process with a progress callback | `BinlogReceiver` thread polled by the same publication loop; seal parses with `verify_files` |
| MySQL raw replay (`run_load`, `previous_gtids`, `program_identity`) | `mysqlbinlog` decode to SQL, then the `mysql` client with the guard script | `previous_gtids_text`, then `replay`: one session takes the advisory lock, checks the reviewed guard condition, and executes `Replayer` statements |
| MariaDB replay (`run_load`, `program_identity`) | `mariadb-binlog` decode, then the `mariadb` client | the same executor. A GTID start position becomes the set of archived GTIDs the target already holds (`exclude_mariadb`) |

The guard keeps its meaning: the same identity, GTID, `local_infile` and log-position comparisons run under the same lock before any statement is applied. A refusal reports `stage: checking_target` and applies nothing. The session executes statements directly, so the client-side `DELIMITER` and `PREPARE` tricks are gone.

Behaviour that differs from the vendor tools:

* **Statement-format LOAD DATA, incidents, XA and compressed events refuse** (`ReplayUnsupported`) where the vendor decoder wrote a local file. The job fails before the first statement is dispatched.
* **MariaDB session collations.** The target cannot name MariaDB 12's UCA-14 collations, so the replay leaves the target's defaults and reports every such id in `unresolved_collation_ids` in the receipt (section 4).
* **Tagged GTIDs** (MySQL 8.4+) still refuse, in both reading and replay.
* The query status variable `updated_db_names` with count 254 (`DROP DATABASE`) is now decoded. A live log exposed it; a regression test covers it.

Still outside this wiring:

* `mysql_binlog_replay.py` replays through MySQL Shell's `util.loadBinlogs`. That is a different utility, not the binary-log tools, and it stays an admitted client tool.
* `mariadb_physical.py` decodes logs with `mariadb-binlog` inside its host-lifecycle point-in-time recovery, which also uses `--stop-datetime`. It moves with the other host-lifecycle steps.

Verification: `test_mysql_binlog_native_wiring.py` runs the archive job, the receiver job and both replay jobs live on `sr-live-mysql`, `sr-live-mariadb` and the two disposable targets. It compares retrieved files byte for byte with the server's, compares replayed data checksums, covers the stale-guard refusal and a corrupted log, and fails if any vendor process starts. The 16 existing binlog test files were adjusted where they faked the tool runner.
