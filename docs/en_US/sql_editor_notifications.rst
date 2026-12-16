SQL Editor notifications (PostgreSQL LISTEN and NOTIFY)
=======================================================

.. note::

   Specification, written 2026-12-15 and **not implemented**. It follows owner
   direction to specify the PostgreSQL provider operation before building it
   (``data_navigator_surfaces.rst`` EDC-04). Nothing here has been run against a
   server. Statements about psycopg were checked against the installed version
   (3.3.4): ``Connection.add_notify_handler`` and ``Connection.notifies`` exist.

Purpose
-------

The inherited Query Tool has a Notifications panel that lists the asynchronous
messages a PostgreSQL session receives: channel, payload and sending process id.
The SQL Editor has none (``docs/QUERY_TOOL_FEATURE_DIFF.md`` gap 3). This page
specifies it as a declared tool of the PostgreSQL family, so the shared SQL
Editor shows it where the engine has it and nowhere else.

Scope
-----

NTF-01. The feature is for PostgreSQL's ``LISTEN``, ``UNLISTEN`` and ``NOTIFY``.
Engines are admitted by a descriptor capability ``sql_notifications`` (see
NTF-11), never by an engine test in UI code. Only PostgreSQL declares it for now.
Engines that speak the PostgreSQL wire protocol without ``LISTEN`` (the
descriptor for each says so) do not declare it.

NTF-02. In scope: a bounded buffer of notifications received by the editor's own
retained session; reading it; starting and stopping a listen on a channel; and
sending a notification. Out of scope: a notification stream outliving the editor
session, delivery to other users, and any message queue semantics. A notification
that arrives while no editor session exists is not seen, as in PostgreSQL itself.

Where notifications are received
--------------------------------

NTF-03. Each editor owns one retained native connection (the provider session).
Listening happens **on that connection**, because ``LISTEN`` is per connection.
A second connection for listening is not opened: it would listen on a different
session from the one whose SQL the person runs and would be a second credential
use.

NTF-04. The provider registers a notification handler on the retained connection
when the session opens (``add_notify_handler``). The handler only appends to a
bounded buffer; it never runs SQL, blocks, or touches the browser. PostgreSQL
delivers a notification to the client while the connection is processing, and a
connection that is idle receives it when the client next reads the socket.

NTF-05. So that an idle session also reports, a read request with the drawer
open drains the connection without blocking: ``notifies(timeout=0)`` while no
statement holds the connection. When a statement is running on it, the read
returns what the handler already buffered and does not wait on the connection.
Neither path may delay a running statement or its cancellation.

The buffer
----------

NTF-06. The buffer holds at most 500 entries per session. Each entry has a
``sequence`` (increasing, never reused in the session), ``received_at``,
``channel``, ``payload`` (up to 8000 bytes, PostgreSQL's own limit; stored as
received, never truncated) and ``sender_pid``. When full, the oldest entries are
dropped and ``dropped`` counts them, so a gap is visible rather than silent.
The buffer is memory only; closing or losing the session discards it.

NTF-07. Notification payloads are **data supplied by other sessions** and may be
sensitive. They are not written to SQL history, activity journals, logs or
telemetry, are not sent to AI context, and are shown as text only (never
interpreted as markup).

Operations
----------

NTF-08. The provider declares operations in ``operations.json`` for the
PostgreSQL family; each has its form or dialog entry and a family test.

* ``notifications_read``: arguments ``session_id`` and ``after_sequence``
  (default 0). Returns ``entries`` with ``sequence`` greater than
  ``after_sequence`` in order, ``last_sequence``, ``dropped`` (total so far),
  ``channels`` (the session's current listens, read with ``pg_listening_channels()``
  on the retained connection when it is idle, otherwise the last known), and
  ``session_state``. Read only; needs the permission that allows using the SQL
  Editor on the endpoint.
* ``notifications_clear``: empties the buffer of this session. Affects nothing
  on the server.
* Listen, stop listening and send are **not** new operations. They are ordinary
  statements run through the Execute path (so they get permissions, history,
  Roll Back on Error and the transaction rules): ``LISTEN "channel"``,
  ``UNLISTEN "channel"``, and ``SELECT pg_notify($1, $2)``. The panel builds them
  with the channel quoted as an identifier and the payload bound as a parameter,
  never by string splicing.

Transaction and session rules
-----------------------------

NTF-09. These PostgreSQL facts are shown in the panel's help text and are not
worked around: ``NOTIFY`` is delivered to listeners only when the sending
transaction commits; a ``LISTEN`` or ``UNLISTEN`` inside a transaction takes
effect at its commit and is undone by a rollback; a session does not receive
notifications it sent itself unless it listens on the channel. With Auto-Commit
off, the panel shows "Uncommitted" beside a listen or send it has issued until
the transaction ends.

NTF-10. If the retained session is lost or reconnected, the buffer is cleared,
the listens are gone (a new connection listens to nothing), and the panel says
so with the reason. The editor does not silently re-issue ``LISTEN`` for the
person: a reconnect is an unknown outcome for what was received during the gap,
and re-listening is offered as an explicit action showing the channels that were
active.

User interface
--------------

NTF-11. A right-drawer view "Notifications" in the SQL Editor, present only when
the endpoint declares ``sql_notifications``. It lists the buffer newest first
(time, channel, process id, payload), filters by channel and payload text, shows
the listened channels with Stop listening for each, a field and button to Listen
to a channel, a Send form (channel and payload) and Clear. While the drawer is
open it reads every 2 seconds and backs off to 10 seconds after 5 reads with no
change; closing the drawer stops reading. Entries carry no editor-load action
(they are data, not SQL). Labels do not name the engine; the capability name is
the only engine-specific thing, and it lives in the descriptor.

Failure and unknown outcomes
----------------------------

NTF-12. A read that fails reports the failure and leaves the buffer as it was.
A send or listen that returns an error shows the server's message and the editor's
ordinary error handling. A send whose outcome is unknown (connection lost during
the statement) is shown as unknown, and is not retried.

Acceptance
----------

NTF-13. Complete only with all of:

* a live PostgreSQL test with two sessions: one listens, the other sends; the
  entry arrives with the right channel, payload and process id, after commit and
  not before, and an idle listening session receives it without running a
  statement;
* the same session sends to itself, with and without its own ``LISTEN``;
* buffer overflow drops the oldest and increments ``dropped``;
* the maximum payload (8000 bytes) arrives intact, as does a multi-byte payload;
* a running statement is not delayed by a read, and cancellation still works;
* reconnecting clears the buffer and reports it;
* the payload appears in no history entry, journal or log line;
* the capability is absent for every other engine and the drawer view is hidden;
* the descriptor validator, the lint counts (no engine branch, no new panel
  under ``Dialogs/``) and the family render test pass.

A test double that returns canned notifications proves the panel, not delivery;
only the live two-session test closes this specification.

Dependencies and open points
----------------------------

* The provider session type and its ``control``/``execute`` seams are owned by
  this project (``providers/postgresql``); no other team's interface is needed.
* To decide before building: whether the idle drain (NTF-05) is safe with the
  provider's current thread model (a statement worker owns the connection while
  it runs; the drain must take the same lock and skip when it is held), which
  needs a read of ``providers/postgresql/execution.py`` and the session registry
  against the retained-session rules.
* To decide with the owner: whether CockroachDB and YugabyteDB YSQL are
  admitted once their ``LISTEN`` support is verified on a live server.
