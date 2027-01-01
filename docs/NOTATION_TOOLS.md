# Studio's own notation tools

*Status: written 31 December 2026. Section 1 and the three decisions in section 6 are the owner's. The rest is proposed. The current state is in the status report, from the records in `tools/status_report/records/notation_tools/`.*

## 1. Direction (owner, 31 December 2026)

ScratchBird Notation (SBN, still written as DDN) is a separate project: a file format and a data exchange format. Its tools are standalone proofs of concept, for checking diagrams and graphs that other projects generate in the format.

Studio makes its own viewer, designer, verifier and converter. The host does most of the work and the browser receives tiled areas. Diagrams can then be far more complex than the proof-of-concept tools allow, while the browser needs less memory and processing.

Two earlier rules point the same way. All calculations stay in the host (EC-3). A library must fit the PostgreSQL Licence (EC-1): the notation's standard does, and its tools are under the GPL.

## 2. What "finished" means

* Every goal in section 3 does its job in Studio's own code.
* The program neither loads nor runs the notation project's tools, in the browser or on the host.
* Those tools are used in testing only, to check what Studio draws and what its verifier says. Where the two differ, Studio is wrong until shown otherwise (owner, 2 December 2026).

## 3. Goals

| ID | Goal |
| --- | --- |
| NT-VIEW-1 | Work out the layout of a diagram on the host |
| NT-VIEW-2 | Draw every diagram type in the notation's standard |
| NT-VIEW-3 | Draw tables, entities and cards by the same rules as the reference drawings |
| NT-VIEW-4 | Send table and entity diagrams as tiles |
| NT-VIEW-5 | Send charts and process diagrams as tiles |
| NT-VIEW-6 | Handle very large diagrams in reasonable time |
| NT-VIEW-7 | Keep only the tiles in use in the browser |
| NT-VIEW-8 | Pan, zoom and fit |
| NT-VIEW-9 | Choose a view of the file |
| NT-VIEW-10 | Export any view as SVG |
| NT-VIEW-11 | Be the only viewer that Studio's screens use |
| NT-VIEW-12 | Stay within the memory the user allows for diagrams |
| NT-VER-1 | Check the syntax and give the place of each fault |
| NT-VER-2 | Check that every reference leads to something |
| NT-VER-3 | Check the rules of each diagram type |
| NT-VER-4 | Be stricter when a design is in review |
| NT-VER-5 | Check catalogs and data before they are read |
| NT-VER-6 | Check a dashboard before it is published |
| NT-VER-7 | List the faults while a person edits, and lead to each one |
| NT-VER-8 | Give the same answers as the reference verifier |
| NT-DES-1 | Add, change, connect and remove the parts of a data model |
| NT-DES-2 | Change one part and leave the rest of the file as its author wrote it |
| NT-DES-3 | Move items, and pin them only when the user asks for it |
| NT-DES-4 | Edit any diagram type through one common set of operations |
| NT-DES-5 | Undo and redo, kept on the host |
| NT-DES-6 | Redraw only what a change affects |
| NT-DES-7 | Edit the notation text directly |
| NT-DES-8 | Save without overwriting another person's change |
| NT-DES-9 | Start a new diagram |
| NT-DES-10 | Edit monitoring dashboards |
| NT-CON-1 | Read an SQL script |
| NT-CON-2 | Read DBML |
| NT-CON-3 | Read a live database |
| NT-CON-4 | Convert a design from one database engine to another |
| NT-CON-5 | Write an SQL change plan |
| NT-CON-6 | Read and write Superset files |
| NT-CON-7 | Read and write Metabase files |
| NT-CON-8 | Read stored catalogs and data back from notation files |
| NT-CON-9 | Combine a person's edits with changes from a database |
| NT-CON-10 | One place to choose a conversion, with one kind of report on what could not be carried over |

## 4. What was measured

On 31 December 2026, on the owner's computer while other work was running:

* A generated data model, 12 columns in each table, uncached: 100 tables took 0.6 seconds, 500 took 8.6 and 1,000 took 34.7. For 1,000 tables the tiles come to about 42 MB in total, and the largest single tile is about half a megabyte.
* Studio's newer drawing code against the notation's 2,895 reference drawings, in their version of 31 December: 1,623 match. The drawings cover 125 diagram types: 71 match in full, 17 in part and 37 not at all. The notation has gained many types since the drawing code was last extended.
* Seven of those drawings did not finish within a limit of 6 to 12 seconds each, and are counted as not matching: 2214, 2244, 2247, 2345, 2382, 2762 and 2819. Two groups that contained some of them had run for more than eight minutes before they were stopped, so at least one drawing may never finish. The cause has not been looked for.
* A chart or process diagram is sent whole, and its SVG export is an empty box with a title.
* A broken document, and a relation to an item that does not exist, produced no message.
* Saving an edited data model lost a comment, a note and a hand-made view.

## 5. Order of work

Each step ends with its tests, a new check of the affected records, and a comparison with the reference tools.

**Step 0. Three repairs.** They can affect people's work today, so they come first: export the drawing itself (NT-VIEW-10), find why some drawings do not finish and put a time limit on every drawing (NT-VIEW-6), and stop an edit from losing the author's text (NT-DES-2). The last one needs a reader that knows where each piece of text begins and ends. The verifier and converter need the same reader, so it is built once, here.

**Step 1. The viewer on large diagrams.**

1. One drawing path: tables, entities and cards go through the newer drawing code, which is already compared with the reference (NT-VIEW-3).
2. Tiles are cut from drawn items for every diagram type (NT-VIEW-5). An item that crosses tiles is sent once and named in the others.
3. Layout time is brought down (NT-VIEW-6): an index of nearby items in place of comparing each line with every box, separate parts of a diagram laid out in parallel, and tiles drawn only when asked for.
4. The browser lets go of tiles it no longer shows (NT-VIEW-7). Far out, it receives a simplified tile.
5. The memory setting (NT-VIEW-12), once tiles can be dropped and drawn again.
6. The diagram types that are not drawn yet (NT-VIEW-2).

**Step 2. The verifier.** Syntax and references first, with the place of each fault (NT-VER-1, NT-VER-2). Then the rules of each diagram type, taken from the standard (NT-VER-3), compared with the reference over a common set of right and wrong documents (NT-VER-8). Then it replaces the Node programs (NT-VER-5, NT-VER-6).

**Step 3. Move the remaining screens.** MySQL spatial, the monitoring screens, starting a new diagram, and the Firebird dashboard editor (NT-VIEW-11, NT-DES-9, NT-DES-10). The spatial screen already draws with Studio's viewer and only loads the other one, so it is a small change.

**Step 4. The designer.** One set of editing operations on the host for every diagram type (NT-DES-4), with undo and redo there (NT-DES-5), redrawing only the tiles that a change touches (NT-DES-6). The four existing designers move onto it one at a time.

**Step 5. The converter.** One place to choose a format and one kind of report (NT-CON-10), with the existing converters behind it. Reading catalogs and data, and combining versions, move out of Node (NT-CON-8, NT-CON-9).

**Step 6. Take the notation project's tools out of the program.** They stay in testing. The front-end build no longer has to rebuild them, and Studio's patches to them, including the size limits, are retired.

## 6. Decisions (owner, 31 December 2026)

1. **The limit is an amount of memory, and the user sets it.** There is no fixed number of tables. The setting says how much memory Studio may use for diagrams, as Inkscape's does (NT-VIEW-12).
2. **Tables may move when the standard's drawing rules are adopted.** Studio never pins an item by itself. An item is pinned only when the user pins it or sets a preference to do so (NT-DES-3).
3. **The notation's website is a source for the drawing resources.** Some of the icons are made by the proof-of-concept code.

How the memory setting would work (proposed):

* One setting for the host and one for the browser, each starting at a share of the memory that is free. The host's is shared by all open diagrams.
* Near the limit, Studio first drops tiles that it can draw again, then keeps finished tiles on disk.
* If a diagram still does not fit, Studio stops that drawing, says how much memory it needs, and offers to show part of it. It never fails by running the computer out of memory.
* Time is still measured and reported for every size, because memory alone does not say whether a diagram is pleasant to use.

Where the drawing resources come from, checked on 31 December 2026:

| Resource | Source | Licence |
| --- | --- | --- |
| Shape formulas | `standard/presentation/reference/shapes.json` | PostgreSQL |
| Line ends and marks | `standard/presentation/reference/marks.json` | PostgreSQL |
| Which icon each role uses | `standard/codex/role-icons.json` | PostgreSQL |
| The outlines of those icons | Tabler Icons | MIT, with its notice |
| Fonts | The font projects: Inter, Source Serif 4, JetBrains Mono, Caveat | SIL Open Font License |
| Symbols drawn by the notation project (for example electrical and process symbols) | The folders `icons` and `symbols` under `website/assets` in the notation project | GPL-2.0-or-later as published |

The owner, 31 December 2026: Studio may use the symbols in the last row under the PostgreSQL Licence. The permission covers the artwork that the notation project drew itself. It does not cover the source code of its tools, or artwork by others in the same folders, which keeps its own licence and notice. The manifest beside the icons names the licence of each one, and is checked for each symbol before it is copied.

The owner, 31 December 2026: every free resource Studio uses is copied into Studio's own tree, not read from the reference copy of the notation's tools. Done for the first five rows: `tools/free_resources.py` fetches each from its own source, and `ddn_render/resources/resources.json` records the source, licence and SHA-256 of every file. No symbols from the last row are used yet. The program still runs some code from the reference copy (reading, checking and changing notation text); Steps 1 to 6 replace it.
