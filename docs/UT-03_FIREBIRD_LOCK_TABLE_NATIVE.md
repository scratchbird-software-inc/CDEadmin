# UT-03: Firebird lock table decoded natively (replaces `fb_lock_print`)

Status: specification and verification suite written 12 December 2026, before the implementation. Owner decision 4 of 12 December 2026 (decode the lock table natively), deadline Alpha .4. Package id UT-03 in `DATA_ENGINE_UTILITY_AUDIT.md`.

## 1. Purpose

`providers/firebird/lock_print.py` ran the vendor `fb_lock_print` against an application-host database and parsed its text. It now reads the lock table file itself, in the application process, and returns the same structured result. No vendor executable is needed.

Sources used: Firebird 5.0.4 `src/lock/lock_proto.h` (block layouts), `src/lock/print.cpp` (what the utility reports and how keys are written), `src/lock/lock.cpp` (compatibility matrix), `src/jrd/lck.h` (lock series). Firebird is licensed under the IDPL; layout facts and the compatibility matrix are used, no code is copied. Oracle: the 5.0.4 `fb_lock_print` run against the same live lock table.

## 2. The lock table file

- Located in the Firebird lock directory as `fb_lock_<id>`, where `<id>` is the database file's device number then inode number, each as 8 little-endian bytes in lower-case hex (`00fc000000000000` `c05cd00000000000` is device 0xfc00, inode 0xd05cc0). It exists only while an attachment to the database exists. No file means "unmapped, no active attachments", reported as before.
- A shared-memory file written by the engine. It is opened read-only and mapped read-only. **The decoder never takes the table's mutex and never writes**, so it cannot stall or damage the engine.
- Header (`MemoryHeader`, 80 bytes): type, header version (must be 2), version (must be 147: platform flag 128 + layout 19), flags (a deleted file is refused), a creation timestamp (days since 17 November 1858 and units of 0.1 ms), and a mutex area. Then the `lhb` header block and its hash table.
- Blocks refer to each other by 32-bit byte offsets from the start of the file (`SRQ_PTR`). Queues are circular doubly linked lists (`srq`).
- Block layouts are exactly those of `lock_proto.h` on a 64-bit Linux build (natural alignment). Any other version or platform flag is refused with the message the utility gives, and nothing else is decoded.

## 3. Consistent snapshot

The table is changed by the engine while it is read. The decoder copies the whole used part of the file, then reads `lhb_acquires` (incremented on every access to the table) again; if it changed, it copies again, up to 8 times. The result says `consistent: true` only when the counter was unchanged across a copy. After 8 failed tries it returns the last copy with `consistent: false`. All decoding works on the copy. Every offset is checked to lie inside the copy and every queue walk is bounded, so a garbage or half-written table returns `unreadable` (with the reason), never an exception, loop or crash.

## 4. Result

Same shape as before (`parse_lock_print_output`):

- `lock_table_state`: `active`, `unmapped_no_active_attachments`, `interactive_sampled`, or new `unreadable`.
- `header`: `version`, `creation_timestamp` (`YYYY-MM-DD HH:MM:SS`), `active_owner`, `length_bytes`, `used_bytes`, `enqueues`, `converts`, `rejects` (denies), `blocks`, `deadlock_scans`, `deadlocks`, `scan_interval`, `acquires`, `acquire_blocks`, `spin_count`, `mutex_wait_percent`, `hash_slots`, `owners_count`.
- `owners`: `offset`, `owner_id` (string), `owner_type`, `pid`, `process_state` (`Alive`/`Dead`), `thread_id`, `flags` (`0x%02X`), `requests_count`, `pending_count`, `waits_on_offsets`, `is_waiting`.
- `locks`: `offset`, `series`, `state`, `size`, `key_length`, `key`, `key_redacted`, `flags`, `pending_request_count`, `requests` (each `request_offset`, `owner_offset`, `granted_state`, `requested_state`, `flags`).
- `requests`: `offset`, `owner_offset`, `lock_offset`, `state`, `mode`, `flags`, `ast_pointers_redacted`.
- New: `consistent`, `engine: 'native'`.

`waits_on_offsets` is the set of owners whose granted or pending requests on the same lock are incompatible with the pending request of this owner, using the engine's compatibility matrix and its rule (a new request is blocked only by requests ahead of it in the lock's queue; a conversion is blocked by any other request). It is the first level of what `fb_lock_print -w` prints.

Keys are formatted as `fb_lock_print` writes them (page `space:page`, relation `id:instance`, transaction and attachment 64-bit ids, existence locks `relation:index`, 4-byte keys as a number, otherwise alphanumerics with `<n>` for other bytes) and redacted unless the review confirmed raw keys, as before. AST routine and argument pointers are never returned.

Option selection follows the utility: `owners`, `locks`, `requests` (the requests of each listed owner), `waiting_only` (only owners with pending requests, the utility's `-n`), `pending_only`, `series`, `history` (not decoded; see section 7).

## 5. Interactive counters (monitoring in real threads)

The utility's `-i` mode samples the header counters every interval for a number of seconds and prints per-second rates. The native sampler does the same in its own **real thread**, started by the caller, so that the application's other work and other monitoring are never blocked and the sampler needs no cooperative scheduling. It runs on the free-threaded Python build, so:

- shared state (the sample list, the stop flag, the result) is guarded by an explicit lock, not by relying on the interpreter lock;
- the thread never holds that lock while it sleeps or reads the file;
- it can be cancelled (a stop event, checked at least once a second), and a cancelled sampler returns the samples taken;
- it ends by itself when the lock table disappears ("Lock table is empty").

Columns and arithmetic match `prt_lock_activity`: acquire group (`acquire/s acqwait/s %acqwait acqrtry/s rtrysuc/s`), operation group, type group (`dblop/s ... misclop/s`, where misclop is the table's remaining operations counter 0), wait group; each a difference over the interval, divided by the interval length, integer division; the average is the difference from the first reading divided by seconds times samples.

## 6. Fixed goals

| Goal | Statement | Test |
|---|---|---|
| G1 | On a live lock table with several owners, every field of `header` equals `fb_lock_print`'s | `test_header_matches_utility` |
| G2 | The set of owners and every owner field equals the utility's, including `pid`, `process_state`, `thread_id`, `flags`, `requests_count`, `pending_count` | `test_owners_match_utility` |
| G3 | The set of lock blocks and every lock field and request list equals the utility's; key text equals it for lock series 1-22 and 30 (the utility's own series table is stale beyond that, see section 8) | `test_locks_match_utility` |
| G4 | The set of request blocks equals the utility's | `test_requests_match_utility` |
| G5 | With one transaction holding a row and another waiting on it, the waiter has `is_waiting`, a non-empty pending count, and `waits_on_offsets` naming the holder's owner; this matches `fb_lock_print -w` | `test_waiting_owner` |
| G6 | Key redaction: keys are `[redacted]` by default and shown only when raw keys were confirmed; no pointer is ever returned | `test_redaction` |
| G7 | Read only: the lock file bytes outside the engine's own changes are untouched, the file is opened `O_RDONLY`, and the decoder takes no mutex (the engine's `acquire_blocks` and `acquires` counters are not changed by a decode) | `test_read_only` |
| G8 | Refusals without exception: no lock file, an empty file, a truncated file, a wrong header version, a wrong table version, a deleted-flag file, random bytes, a queue that loops, an offset outside the file | `test_refusals` |
| G9 | A table written to while it is decoded either gives `consistent: true` with a coherent result, or `consistent: false`; it never raises | `test_concurrent_writes` |
| G10 | The lock file is found from the database file by device and inode, and a database with no attachment gives `unmapped_no_active_attachments` | `test_discovery` |
| G11 | `execute_lock_print` returns the same result keys as before, with no vendor executable started and no `fb_lock_print` binary present in the runtime | `test_execute_without_binary` |
| G12 | The threaded sampler: returns samples at the interval; rates equal the utility's counters arithmetic on the same readings; can be cancelled within 1.5 s; ends when the table disappears; does not block a second sampler or a decode running in other threads (both complete in the time of one); 16 threads decoding while a sampler runs give no error | `test_sampler_*` |
| G13 | Threaded safety statement: all shared sampler state is under an explicit lock (source check), and the suite is run both with the interpreter lock enabled and, where a free-threaded build exists, disabled | `test_sampler_state_guarded` (free-threaded run reported separately) |

## 7. Not covered

- The lock manager history ring (`-h`) and the event log are not decoded; a request for them returns the existing "not available" form. No caller of the product uses them (the review form offers them; this is a gap to report to the owner).
- Lock tables written by another platform or Firebird version are refused, not translated.
- The deep recursive wait chain printed by `-w` beyond the first level is not reproduced; the first level and `is_waiting` are.
- This host has only a GIL build of Python (3.12, 3.14); the free-threaded run of G13 cannot be done here and will be reported as not run until such a build is available.

## 8. Findings from building it (12 December 2026)

1. **`fb_lock_print` carries a stale copy of the engine's lock series numbers** (`print.cpp` has its own `lck_t` that still lists `LCK_shared_counter` and `LCK_tra_pc` and lacks the engine's `LCK_tpc_init`, `LCK_tpc_block` and later). Its key text is right for series 1 to 22 and 30 and wrong for locks in between. The native decoder uses the engine's own numbering (`src/jrd/lck.h`), so it is more accurate than the utility for those locks.
2. **The old text parser dropped `key` and `flags` for locks with no key** (the utility prints `Key: <none>` with no comma). The native result reports `key: '<none>'` and the flags.
3. **`own_thread_id` is a 4-byte thread id on Linux**, not a pointer-sized value; mirrored in the layout, verified against the utility.
4. **Interactive sampling**: the old adapter passed `interactive_seconds` and `interactive_interval` to the utility as `seconds-per-sample` and `number-of-samples`, in that order, so its names and validation did not match what ran. The native sampler uses the meaning the names and validation state: sample every `interactive_interval` seconds for `interactive_seconds` seconds.
5. The `read_audit_log` trace action in `workspace/service.py` reads `host_scope['runtime_root']`, a key `resolve_host_scope` never provided. Not changed here; reported.

## 9. Result

`tools/tests/test_firebird_lock_table_native.py`: 16 passed against a live Firebird 5.0.4 embedded engine (a holder process with a transaction waiting on another's row, and a busy writer process for the concurrency test), with `fb_lock_print` used only as the test oracle. G1 to G4 matched the utility field for field on 5 owners, 111 locks and 203 requests. The existing `test_firebird_lock_print.py` (3 tests, adapted) and the `FB-UI-02` Jest test pass.

Callers changed: `lock_print.py` (no binary, no subprocess, no text parser; the review shows a read plan instead of command-line arguments), `workspace/service.py`, `FirebirdLockPrintWorkspace.jsx` (labels; the raw-output panel is gone because there is no raw text), the Firebird `tools.json` label, and the Jest spec.

**Not run**
- G13's free-threaded run: this host has only GIL builds of Python (3.12.3 and 3.14.6). The sampler's state is guarded by an explicit lock (source test) and 16 decoding threads plus two samplers ran without error, but a free-threaded interpreter was not available.
- A lock table written by a Firebird other than 5.0.4, or on another platform (refused by version, as designed).
- History ring and event log (section 7).
