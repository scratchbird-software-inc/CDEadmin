# The status report

*Written 31 December 2026 from the owner's decisions of that day. The Data Developer module was the pilot. The other modules were audited on the same day by reading the code.*

The status report says what works, what is partly done and what has not been started, and why the work is being done. It is made by a program from records kept in `tools/status_report/`, and it is the folder `status` of the project website (owner, 1 January 2027). It has the frame, the menus and the colour schemes of the site, and stands in its main menu. Nothing is published until the owner approves it.

**No other page of the website says how far the program is.** Such a statement grows old as the work goes on; the report is made again from the code. `tools/tests/test_website.py` checks this.

One exception (owner, 1 January 2027): the page of each module marks its features as working, partly working or planned. `tools/website/build.py` counts the marks from `website/status/resources/status.json`, so they are made again with the report and nobody types them. A feature is working only when every accepted part of it does its job. The attribute `parts` of a row names the work areas, groups and dialogs that the feature is made of; the build stops when the report no longer has one of them.

## 1. Tone

Honest, straightforward, humble and forward looking. The report is not marketing: it makes no comparison that says this project is better than another. A reader should be able to see how the work is going and why it is being done.

It says openly that AI writes much of the code and that AI made the audit.

## 2. Why the project exists

*The first page of the report shows the paragraphs below. Correct them here. (Owner's account, 31 December 2026.)*

ScratchBird Studio began as a tool for building something else: the ScratchBird Engine, a Convergent Data Engine. We use that name because the ScratchBird Engine is meant to be far more than a database. Its design is closer to an operating system or a virtualisation system.

The ScratchBird Engine has been tested and works up to a point. AI helps write its code, and at times the AI lost sight of the design and wrote parts that go against it. Full testing showed this, so we are taking out whole sections and writing them again. It is an independent open-source project in active development, and no completion date has been set.

The ScratchBird Engine brings together features from 24 open-source database engines. To do that properly, we need to see how each engine really behaves: run the same task on all of them, then compare the results with the ScratchBird Engine. Studio was started for that work, and as the place to build the screens the ScratchBird Engine will need. A recorded comparison of the engines is still the goal.

Studio has since become a project of its own. It is a standalone tool for working with many databases, as DBeaver is, with most of its attention on the low-level features of each engine. Many of its modules were designed with the ScratchBird Engine in mind, but they are useful with today's databases, and this report describes them by what they do with those.

For now, Studio keeps its own data in FirebirdSQL, the engine closest to the ScratchBird Engine's design. The diagrams in this report are written in ScratchBird Notation, which began as a library inside Studio and is now a separate project too. Any of the three may outlive the others. Support for the other database engines will stay.

There is a lot left to do. We would like you to be able to see how the work is going, what is missing, and why we are doing it. The ScratchBird Engine will have a status report of its own, so please look there for its details.

## 3. Names

The owner has decided the names below. The logos stay the same. Public text uses the full names (owner, 1 January 2027). SBS, for Studio, and the other short forms are for messages between people and agents. **The rename is partly done.** On 31 December 2026 the documents people read (README, notices, wiki, manual, guides) and the website took the new names, and `tools/name_check.py` finds any use of the old one. The program's screens, translations, program text and pictures followed on the same day. Still to do, by a plan of its own: the repository name, `cdeadmin` paths, and the old identifiers kept so that existing set-ups and saved work still open (saved-file format names, environment variables, project folders and stored settings). Records of the past keep the name they were written with.

| Name | What it is |
| --- | --- |
| ScratchBird Engine | The database engine: a Convergent Data Engine. Open source |
| ScratchBird Studio | This project. Formerly ScratchRobin, or Robin. SBStudio is the name of the program file |
| ScratchBird Notation, SBN | Formerly Diagram Design Notation (DDN). Its files end in `.sbnd`, `.sbna` and `.sbnn`. Studio writes these and still opens files saved as `.ddn` |
| ScratchBird Studio Enterprise | Coming soon. Commercial: Studio with more functions for small groups, on servers of their own |
| ScratchBird Collaboration | Coming soon. Commercial: a subscription service on the web. Formerly Weaver |
| SBsrv | The ScratchBird server |
| SBSql | The SQL language of the ScratchBird Engine |
| SBiSql | The interactive command-line client |
| SBBackup | The backup utility |
| SBSec | The security utility |
| SBMgr | The instance manager on each node |
| SBcMgr | The cluster version of SBMgr |

## 4. Stages

| Stage | Meaning |
| --- | --- |
| Complete | Reviewed and accepted by a person |
| Staged | Reviewed in a browser by the AI assistant (Claude) |
| Tested | Every accepted part is there, in its place and working, and passes its tests; not yet reviewed in a browser |
| Partial | Some of it is there, with the percentage |
| Blocked | Waiting on something that must come first |
| Planned | An accepted goal of the project, not started |
| Proposed | A possible addition, not accepted |

The rules behind them:

1. **A percentage is counted, never estimated** (owner, 31 December 2026). A control has four elements: its button is in its place on the bar of that work area, the button can be clicked, the control does its job, and the button shows its own icon. Two of the four is 50%. A job that is only partly done is not done, and the note says what is missing. A stand-in icon is not its own icon. Two work areas have no icon bar by design: the frame around every module, and the engine panels that open from the menu of the tree. `no_bar` in their record says so, and only the job counts there, as in a dialog. The owner has not confirmed this yet.
2. **Proposals are counted apart** and never change a percentage.
3. **Automation can lower a stage and never raise one.** Staged and Complete exist only as recorded reviews. A review stops counting when the code it covered changes, and the page then says that it needs to be reviewed again.
4. **Only a test that passed is proof.** A skipped, missing or failing test is shown as such. A control needs a passing test for its screen part and for the part behind the screen, where it has both. Where every control works but not all are proven, the stage stays Partial and the page says "All work, not all proven". Tests that need a live server are linked too, so a skipped one shows.
5. **Placement and appearance are part of the work.** A control that does its job from a button in another place is Partial.
6. **Every level is an average weighted by size and complexity** (owner, 31 December 2026). Each control and dialog part has a complexity: simple (weight 1), moderate (5), complex (20) or major (60). A button group, a dialog, a work area or a module weighs the sum of what is in it. So 100 simple controls (100) outweigh 5 simple ones (5), and 2 major ones (120) outweigh both. The weights and what each word means are in `settings.json`. Averages stay exact and are rounded down only when shown. A dialog part is graded for the part alone, because the control that opens the dialog carries the job.
7. **A control that belongs to two work areas is judged in each,** and may be at different stages. A shared dialog is recorded once, has its own page and chart, and is one line item, with the weight of its parts, in every work area that can open it.
8. **The report is strict on purpose.** It is used to check every state again, so a doubtful element counts as not done.
9. **"Does its job" is always shown beside the percentage,** so that a placeholder and a working control in the wrong place are not mistaken for each other.

Studio's own notation tools (viewer, designer, verifier and converter) are a module of shared tools. Their parts have no button on an icon bar, so each is judged on its job alone, as the parts of a dialog are, and only when Studio's own code does that job. `"kind": "tools"` in `settings.json` marks such a module. The goals and the plan are in `docs/NOTATION_TOOLS.md`.

Every level has its own chart, and all of them are views of one notation file. A group of five or more controls gets a chart of its own, and a work area with more than ten line items is drawn as several charts. The averages are the same either way.

The owner signs off for now. Others may be able to later, so a record holds the approver's role. The public pages show the date, not a name.

## 5. What is held back

* Security faults that are not fixed yet. Only their number is published. The faults were found by reading the code and have not been tried. The number is in `settings.json` under `security_faults`, with its date, and is changed by hand when one is found or fixed. The details stay outside the repository.
* Some plans for later versions, until the owner settles them. The terms are in a private file outside the repository, named by `SR_HELD_BACK`. `check` refuses a record that uses one, and says so when the list is not set.

## 6. The records

`tools/status_report/settings.json` holds the names, stages and modules. `tools/status_report/records/<module>/<area>.json` holds one work area each:

* `bars`: the icon bars that belong to the area. Whether a button is in its place, can be clicked and shows its own icon is read from the program's own bar code (`bars.mjs`), not from the record. `button` names a control's button when the program labels it differently, and is `false` when the button of that name does something else;
* `controls` and the `parts` of each dialog: `state` (`working`, `partly`, `missing` or `proposed`), `complexity`, a `note` that says what is missing, `evidence` and `tests`;
* `evidence`: a file, a piece of its text, and a hash of the code found there. Line numbers are not used, because they move;
* `tests`: the exact tests that prove it;
* `uses`: the shared dialogs the area can open, each kept in `records/shared/`;
* `screens`: photographs of the program, each with its file name, date and caption. The pictures are kept outside the repository, and `build` is told where with `--screens`;
* `seen`: that a control was used in the running program: `result` (`worked` or `failed`), `date`, `engine` and, when only part of it was tried, `limit`. A control that failed counts as partly done whatever its tests say. No `seen` means nobody has used it yet;
* `depends_on`, `placement`, `audited` and `reviews`.

`tools/status_report/results/<module>.json` holds the last collected outcome of each linked test.

## 7. Keeping it current

| Command | What it does |
| --- | --- |
| `make status-report-check` | Checks the records against the code and has the notation's verifier read every diagram |
| `make status-report` | Does all of the below in one go: runs the linked tests, checks the records, keeps today's figures, and puts the new report in `website/status/` in place of the old one. Test output and photographs are in `STATUS_WORK` (by default `temp-workarea/status-report` beside the repository) |
| `make status-report STATUS_OUT=DIR` | The same, and leaves the website as it is: `DIR` gets a copy of the whole website with the new report in it |
| `python tools/status_report/status_report.py collect --jest FILE --junit FILE` | Takes test outcomes from Jest (`--json --outputFile`) and pytest (`--junitxml`) |
| `python tools/status_report/status_report.py reaudit AREA` | Records that the changed code of an area has been read again |
| `python tools/status_report/status_report.py build --screens DIR [--out DIR]` | Draws the diagrams and writes the pages from the outcomes collected last. Takes about a minute |

`check` fails when the code a control points at is gone, or a linked test no longer exists. It lists code that changed and needs reading again, and every button the program shows that has no record yet, so a new control cannot go unnoticed. New goals in a module's specification appear on its page as goals with no control. A new control has no figure until it is recorded with a complexity.

Beside the pages for each module, the report has pages that go across all of them. They are made from the same records and from the program's own code, so they change with it:

| Page | What it shows |
| --- | --- |
| Navigators | The navigator of each module as designed, beside a photograph of the one in the program |
| Icon bars | The bar of every work area, drawn from the code. The page of a work area shows the designed bar beside it |
| Dialogs | Every dialog with its drawing from the design, its state and its parts, and the dialogs that the code has beyond the design |
| Sections | Each group of buttons that several bars share, drawn with its icons, and where its use differs |
| Actions and icons | Every action, with the icon it has, one that is drawn and not shown yet, or a mark that one must be drawn |
| Coverage | What is judged and what is not (section 9) |
| Release gate | What each release means, the conditions for Alpha 0.4, and a page for each alpha gate with the list of what is left (`release_gate.json`, `alpha_gates.json`) |

The diagrams are written as notation text and drawn on the host by Studio's own renderer. `make status-report-check` has the notation project's verifier read them as well (`verify.mjs`), so that they are right for its tools too. Only the review in a browser needs `SR_PLAYWRIGHT`, the folder that holds the `playwright` package.

The report is in English. The frame around it follows the language of the reader, and says so. When the menus or the footer of the site change, `tools/website/build.py` renews the frame of the report's pages without making the report again.

The check is not yet part of `make check-gates` or `verify_all.sh`. That follows when the owner has approved the pilot.

## 8. Decided and still to do

* **ScratchBird support** is no longer part of Alpha 0.4. It is blocked until the ScratchBird Engine is ready. The beta begins only when every module is built and all 25 databases are fully supported: the 24 open-source ones and the ScratchBird Engine (owner, 1 January 2027).
* **The baseline** is a goal of the project (Planned): a recorded comparison of how the reference engines behave, to hold ScratchBird against. It needs a short specification of its own.
* Data Developer was used in a browser on 31 December 2026, with two SQLite sample databases. What was found is in `docs/ALPHA400_FINDINGS.md`, items 135 to 153. Live servers were not used.
* The other modules, and twenty more database engines, were audited on 31 December 2026 by reading the code. They have not been used in a browser for the report. What was found is in items 155 to 354 of the same list.

## 9. Reading the code again

`update` writes the list of what must be read again. It never decides these itself. Whoever reads, a person or an AI assistant, follows the same rules, so that the result is the same kind of result:

1. Start from the screen. Find the code that runs when the control is used, and follow it to the host code that does the work. Point `evidence` at both.
2. `working` means that the whole job named in the specification is done by this program's own code. If any part is missing, it is `partly`, and the note says what is missing. If nothing does the job, it is `missing`.
3. When in doubt, choose the lower state. A test that was skipped proves nothing.
4. Set the complexity by its written meaning (section 4), not by how long the code is.
5. Record `seen` only for what was really used in the running program, control by control, and check the result in the database or file, not only the message on the screen.
6. **Record faults; do not repair them.** A fault gets the next number in `docs/ALPHA400_FINDINGS.md` and a line in `tools/status_report/findings.json`. Unfixed security faults go in neither: only their number is published.
7. **Prove that the screen is reached.** Code that no open page uses does no job. `reached` in the record says how a person opens the work area, and a part of the program that nothing mounts is `missing`, with a note that the code exists.
8. A `working` control that takes more than one step needs `evidence` on the host as well. Where none is needed, `client_only` says why.
9. **A shared section of a bar (Find, Arrange, Attach and so on) is judged in each work area by its own wiring,** not by whether the section works somewhere else.
10. **A general button is not the button of any one control.** One button that adds whichever kind is chosen in a form goes in `other_buttons`. The jobs it does still count as done.
11. A job that can only be done in an older screen (the BI screens before Analytics, or the interface inherited from pgAdmin) is not in its place. Its state says whether the job is done, the note names the screen, and it gets no button.
12. **Data & Engine Manager is judged on all six engines** its specification names (PostgreSQL, MySQL, MariaDB, SQLite, DuckDB and Firebird). `engines` holds the result of each: `working`, `partly`, `missing`, or `none` where the engine has no such thing. The state is `working` only when every engine that can have it has all of it, `missing` when none has any, and `partly` for everything between, with a note that names the engines. A declared operation is a place to start reading, not proof.
    The twenty connections to other engines are judged in a section of their own, each on the same twenty jobs from `tools/status_report/engine_parts.json`: basic connection, everyday work and administration. Basic connection has its own percentage, because a figure for everything together hides it. A job that an engine cannot have goes in `not_applicable`, with the reason. A connection that accepts one server version only is `partly`.
13. A control that the specification still marks as proposed stays `proposed`, unless the owner has accepted it somewhere else. `accepted_from` then says where.
14. Test titles must exist, and a test is named only for what it checks. A test of the store does not prove the screen.
15. Then run `reaudit AREA` and `update`.

A module that has never been read starts with `python tools/status_report/draft.py skeleton MODULE FOLDER`, which lists everything `docs/visual-specification` accepts, with every verdict empty. `merge` turns the filled drafts into records, and refuses one that leaves something out or points at code, tests or buttons that are not there.

### Using the program automatically

`tools/status_report/browser/<module>.mjs` holds the review of a module as a script: it uses the screens as a person does and then checks the outcome in the database. `update` runs it when `SR_APP_URL` names a running copy of the program made for this, with `SR_FIXTURES` naming the folder of its sample databases (each with a `.baseline` it is put back to). A flow that stops working takes "seen working" away and asks for a new reading; it does not say that the program is broken, because the script may be out of date. It never turns a recorded failure into a success, and it never makes a work area Staged.

### What the report covers

The first audit took its list of work areas only from the visual specification. The owner then found that settings, AI and the editor for actions, icon bars and colours were missing from it. It also left out the engines beyond the first six. Three things were added to make such a gap visible:

* **A second source for the lists.** `tools/status_report/areas/<module>.md` lists the controls of screens that the program has and the visual specification does not. Each says where its list was taken from, and the page of the work area repeats it.
* **A check of the whole program.** `tools/status_report/coverage.json` sorts every page the program can open and every file of its code: to the work areas that judge it, to shared code, to older code that will be replaced, or to "not audited". `check` and `update` stop when they meet a page or a file that it does not mention. The result is the Coverage page, and what is not audited is also on the first page.

* **A count of what no control names.** The check stops for a new page or for code in a new place. It does not stop for a new screen in a folder that is already sorted. The Coverage page therefore counts the files that no control names as evidence, and lists the screens among them. Such a file can be a part of a screen that was read, or something that was missed. Going through that list is work still to do.

That a file belongs to a work area does not mean that it was read. The evidence of a control names what was read for it.

## 10. History and what is left

* **Reconstructed history.** For each control, the first commit from which all the code and tests its record points at have been there without a break. It means *code complete since*, not *working since*: on 28 December 2026 a change broke nine screens while every piece of code was still there. The history starts at commit `240fdca5d`; everything before it is inherited from pgAdmin.
* **Recorded history.** `results/snapshots.json` keeps the figures of each run, with the number of controls and the version of the rules (`rules_version` in `settings.json`). Raise that version when the way of counting changes.
* **What is left.** The weight of the missing jobs, divided by the weight finished for each hour seen in commits, as a range. The method tests itself on past work each time. It says "do not plan with this figure" until there are 30 commits, the test on past work held, and heavier controls really took longer. On 31 December 2026 the last of these was not so: the weights were made for scoring, and did not follow the time taken.
* It covers only the missing jobs, and only the audited modules. Icon bars, repairs, live servers, translation and a person's acceptance come on top.

## 11. Resources for websites

`update` writes a `resources` folder beside the pages:

| File | What it is |
| --- | --- |
| `charts/*.svg` | Pie, stacked bar and Gantt charts. Each file holds the letters it uses, so `<img src="...">` is enough |
| `fragments/*.html` | A table of the modules, and one figure for each chart, to include in a page |
| `status.json` | Every figure, control, fault and forecast as data (format `sbstudio-status@1`) |
| `manifest.json` | The name and hash of every file, and what it was made from |
| `example.html` | A plain page that uses them |

File names stay the same from one run to the next. No file holds a person's name, an address or a commit message.
