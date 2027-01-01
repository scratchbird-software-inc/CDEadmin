# Engineering constraints

*Documentation last reviewed: 4 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day from the owner's direction; the places it points to were read, not re-run.*

Owner direction, 4 December 2026. These apply to all new work and are the test for a change that touches a dependency, the
place a calculation lives, or how code is written. PostgreSQL Licence.

| ID | Constraint | What it means in practice |
| --- | --- | --- |
| EC-1 | **Outside libraries must be compatible with the PostgreSQL Licence, or be rewritten from scratch.** | Check a library's licence before it is added; record its licence and attribution (the `NOTICE` file) before anything refers to it. A library under a licence that is not compatible is not used; its job is written here instead. Permissive licences (MIT, BSD, Apache 2.0, and the PostgreSQL Licence itself) are the candidates. This is the same rule as the one for third-party assets in `AGENTS.md` (2026-11-29). |
| EC-2 | **Python is compiled to native code** (Cython or an equivalent). | Write code that compiles well: ordinary functions and classes, no import-time side effects, no dependence on runtime patching of modules. The packaging plan is in `docs/en_US/native_packaging_and_driver_packs.rst`. |
| EC-3 | **All calculations stay in the host application.** JavaScript is only for user interaction and display. | A decision, a status, an ordering, a parse, a schedule or a rule belongs in Python under `web/pgadmin/cdeadmin/`; the page draws what the host returns and sends what the user did. |
| EC-4 | **Optimise as far as is practical, on a Python that does real multi-threading.** | The target runtime is a free-threaded CPython, so shared mutable state needs a real lock; do not rely on the GIL for safety. Which build is installed today, and what still blocks a GIL-free full product, is in `docs/en_US/python_runtime_policy.rst`. |

## Where the current code departs from them

Recorded so it can be fixed; not a claim that it is fixed.

* **EC-3, the user dashboard: fixed on 4 December 2026.** The decisions about what to notify, the tray, the tile rules and the layout application were computed in JavaScript and are now in the host (`web/pgadmin/cdeadmin/user_dashboard/tiles.py`, `alerts.py`, `view.py`; see `docs/USER_DASHBOARD.md` section 10d). The page keeps only interaction state and the words of the tiles. The rest of the front end was audited by scan and sampling on 4 December 2026: `docs/EC3_AUDIT.md` lists the departures (seven groups with no host counterpart, among them the AI module's approval decisions, the SQL builder's option model, completion, the SBN fallback scene and BI layout), the rules held twice, and the order to fix them.
* **EC-3, diagrams: on the host since 1 January 2027.** The browser shows the host's tiles and sends a person's changes back. Since the same day the host also writes the rankings, trends, lists and maps that the browser used to put together (finding 372). Not notation diagrams, and still drawn in the browser: the line and pie charts of the inherited PostgreSQL dashboard, the graph of a query result in the inherited Query Tool, and the line charts of the object dashboards.
* **EC-4, diagrams.** The search for connector routes is C++ (`tools/native/drawing_kernel/`), with the same search in Python for a computer where it is not built.
  The compiled part runs without the interpreter lock. `tools/development/dev.sh drawing` builds it, and so do the `frontend` stages and the packages. What was
  measured is in `docs/NOTATION_TOOLS.md`, section 4.
* **EC-4.** The native ports of the PostgreSQL utilities (`web/pgadmin/cdeadmin/providers/postgresql/native_tools/bin/`) run
  their clients as Python threads, and say so; they are for checking a workload, not for measuring peak throughput.
* **EC-1, Excel.** Excel export of assets uses openpyxl (MIT, with its dependency et_xmlfile, MIT), added by owner decision on 28 December 2026 (`requirements.txt`, `work_store/asset_xlsx.py`). Import still uses the module's own reader.
