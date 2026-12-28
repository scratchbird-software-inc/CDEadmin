# Design & Planning: work areas, icon bars and dialogs

*Documentation last reviewed: 27 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

Text form of the visual specification for **Design & Planning** (navigator: Design Navigator). The written requirements are in `docs/DESIGN_PLANNING.md` and stay the contract: a control tagged `DP-…` implements that requirement. A control marked **[NEW]** is a proposal added during the visual review because it is logically needed or current commercial products have it; it is **not** a requirement until the owner accepts it and it is written into the module specification. Derived from: docs/DESIGN_PLANNING.md; benchmarks: ER/Studio, ERwin, Lucidchart, draw.io, Visio, Miro, Figma, Balsamiq, MindManager, Enterprise Architect.


| Work area | Purpose | Tabs | Controls | [NEW] | Dialogs planned / existing |
| --- | --- | --- | --- | --- | --- |
| [Model designer](#design-planning-model-designer) | Conceptual, logical, physical and deployment models of the data. | 6 | 53 | 19 | 3 / 0 |
| [Compare and change plan](#design-planning-compare-and-change-plan) | Model, database and files side by side, then a reviewed plan. | 3 | 21 | 7 | 1 / 0 |
| [Diagram](#design-planning-diagram) | Any diagram: flowcharts, C4, BPMN, UML, network, org charts, swimlanes, timelines and Gantt charts. | 7 | 91 | 74 | 2 / 0 |
| [Landscape](#design-planning-landscape) | Hosts, databases and links with live status; racks and cloud. | 4 | 33 | 12 | 1 / 0 |
| [Whiteboard](#design-planning-whiteboard) | Free-form drafting before everything is known. | 4 | 25 | 13 | 0 / 0 |
| [Mind map](#design-planning-mind-map) | Branches that link to work, assets, tables and tickets. | 4 | 33 | 19 | 1 / 0 |
| [Document](#design-planning-document) | Documents, the data dictionary and published pages. Built 28 December 2026: the Markdown editor with live preview, formatting buttons, [[kind:name]] links with broken-link marks, publish as PDF, Word, ODT, HTML and Markdown, and search; Git, images and diagram links are not built. | 4 | 37 | 8 | 1 / 0 |
| [Data dictionary](#design-planning-data-dictionary) | Every table and column of a model with what it means, who owns it and how sensitive it is. | 4 | 22 | 1 | 0 / 0 |
| [Screen mesh designer](#design-planning-screen-mesh-designer) | Wireframes of forms and screens, linked to data and to each other. | 5 | 43 | 43 | 2 / 0 |
| [Cube designer](#design-planning-cube-designer) | Dimensions, measures and aggregations. | 4 | 21 | 17 | 1 / 1 |

## <a id="design-planning-model-designer"></a>Model designer

Conceptual, logical, physical and deployment models of the data.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-model-designer.html` of the visual specification.

### Tabbed icon bar

**Model**

* Add: Entity `DP-ERD-04`, Relationship, Note, Delete
* Level: Level `DP-ERD-01`, Conceptual, Logical, Physical, Deployment
* Subject: Subject area **[NEW]**, Domain **[NEW]**, Data type map **[NEW]**

**Versions**

* Versions (shared section *Versions and history*): Save point `DP-ERD-06`, History, Compare, Undo
* Review: Naming standards `DP-ERD-05`, Check model **[NEW]**, Waive `DP-ERD-05`

**Files**

* Files: Import `DP-ERD-02`, Export, Generate SQL
* Exchange: Import DBML, Import DDL `DP-ERD-02`, Export DBML **[NEW]**, Export PNG `DP-ERD-08`
* Reverse: From database `DP-ERD-09`, Design from table

**Attributes**

* Columns (shared section *Columns*): Add column **[NEW]**, Key **[NEW]**, Index **[NEW]**, Constraint **[NEW]**
* Data: Type **[NEW]**, Default **[NEW]**, Description `DP-D5`, Owner `DP-D5`, Sensitivity **[NEW]**

**Layout**

* Arrange (shared section *Arrange*): Tidy `DP-ERD-08`, Align, Pin, Distribute **[NEW]**
* Notation: Crow foot `DP-D6`, IDEF1X **[NEW]**, UML **[NEW]**, Chen **[NEW]**
* Show: Show keys **[NEW]**, Show types **[NEW]**, Compact **[NEW]**

**Generate**

* Generate: Generate SQL `DP-SRC-01`, Change plan `DP-ERD-07`, Data dictionary `DP-DOC-01`
* Compare (shared section *Compare*): Compare to database `DP-SRC-03`, Compare to files

### Proposed additions awaiting an owner decision (19)

* Subject area (Model / Subject)
* Domain (Model / Subject)
* Data type map (Model / Subject)
* Check model (Versions / Review)
* Export DBML (Files / Exchange)
* Add column (Attributes / Columns)
* Key (Attributes / Columns)
* Index (Attributes / Columns)
* Constraint (Attributes / Columns)
* Type (Attributes / Data)
* Default (Attributes / Data)
* Sensitivity (Attributes / Data)
* Distribute (Layout / Arrange)
* IDEF1X (Layout / Notation)
* UML (Layout / Notation)
* Chen (Layout / Notation)
* Show keys (Layout / Show)
* Show types (Layout / Show)
* Compact (Layout / Show)

### Dialogs opened from here

* **New model** (Wizard; planned). Fields: Template or catalogue or DDL or DBML; Engine; Levels. Buttons: Cancel, Create.
* **Naming standards waiver** (Simple input; planned). Fields: Rule; Element; Reason. Buttons: Cancel, Waive.
* **Data type map** (Simple input; planned). Fields: From engine; To engine; Mappings; Lossy items. Buttons: Cancel, Save.

## <a id="design-planning-compare-and-change-plan"></a>Compare and change plan

Model, database and files side by side, then a reviewed plan.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-compare-and-change-plan.html` of the visual specification.

### Tabbed icon bar

**Compare**

* Compare (shared section *Compare*): Compare, Model to database, Model to files, Versions
* Carry: Select all, Model to database, Database to model
* Plan: Change plan, Check rows, Review, Save file

**Filters**

* Show: Added, Removed, Changed, Same **[NEW]**
* Group: By kind **[NEW]**, By schema **[NEW]**
* Ignore: Ignore rules **[NEW]**, Ignore case **[NEW]**

**Report**

* Report: Difference report **[NEW]**, Export **[NEW]**

### Proposed additions awaiting an owner decision (7)

* Same (Filters / Show)
* By kind (Filters / Group)
* By schema (Filters / Group)
* Ignore rules (Filters / Ignore)
* Ignore case (Filters / Ignore)
* Difference report (Report / Report)
* Export (Report / Report)

### Dialogs opened from here

* **Change plan** (Simple input; planned). Fields: Statements in order; Destructive warning. Buttons: Save file, Cancel, Send to Data Developer. Reuses section: Check.

## <a id="design-planning-diagram"></a>Diagram

Any diagram: flowcharts, C4, BPMN, UML, network, org charts, swimlanes, timelines and Gantt charts.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-diagram.html` of the visual specification.

### Tabbed icon bar

**Diagram**

* Add: Shape, Connector, Note, Text **[NEW]**, Image **[NEW]**, Container **[NEW]**
* Notation: Notation `DP-D6`, Flowchart, C4, BPMN, UML class **[NEW]**, UML sequence **[NEW]**, UML state **[NEW]**, UML activity **[NEW]**, Use case **[NEW]**, Network **[NEW]**, Org chart **[NEW]**, Swimlane **[NEW]**, Gantt chart **[NEW]**, Timeline **[NEW]**, Venn **[NEW]**, Tree **[NEW]**
* Libraries: Shape libraries **[NEW]**, Search shapes **[NEW]**, Custom shapes **[NEW]**

**Format**

* Fill and line: Fill **[NEW]**, Line **[NEW]**, Shadow **[NEW]**, Opacity **[NEW]**, Corner **[NEW]**
* Text: Font **[NEW]**, Size **[NEW]**, Colour **[NEW]**, Alignment **[NEW]**, Wrap **[NEW]**
* Style: Copy style **[NEW]**, Paste style **[NEW]**, Themes **[NEW]**, Default style **[NEW]**
* Effects: Gradient **[NEW]**, Sketch look **[NEW]**

**Connectors**

* Route: Straight **[NEW]**, Elbow **[NEW]**, Curved **[NEW]**, Auto-route **[NEW]**
* Ends: Arrowheads **[NEW]**, Line style **[NEW]**, Label **[NEW]**, Jump lines **[NEW]**
* Ports: Connection points **[NEW]**, Snap to shape **[NEW]**

**Arrange**

* Layout: Tidy, Align, Pin, Distribute **[NEW]**, Auto-layout **[NEW]**
* Order: Bring forward **[NEW]**, Send back **[NEW]**, Group **[NEW]**, Lock **[NEW]**
* Guides: Grid **[NEW]**, Snap **[NEW]**, Rulers **[NEW]**, Layers **[NEW]**

**Data**

* Bind: Bind to data **[NEW]**, Data-driven colour **[NEW]**, Live status `DP-LAND-03`
* Properties: Custom properties **[NEW]**, Tooltips **[NEW]**, Links **[NEW]**
* Charts: Embed chart **[NEW]**, Embed table **[NEW]**

**Review**

* Comments: Comment **[NEW]**, Resolve **[NEW]**, Mention **[NEW]**
* Present: Present mode **[NEW]**, Slides **[NEW]**, Share link **[NEW]**
* Version: Save point, History, Compare

**Export**

* Export (shared section *Export*): Export SVG `DP-ERD-08`, Export PNG, Export PDF, Export Visio **[NEW]**, Export draw.io **[NEW]**
* Import (shared section *Import*): Import draw.io **[NEW]**, Import Visio **[NEW]**, Import Lucidchart **[NEW]**, Import Mermaid **[NEW]**
* Report: Add to report **[NEW]**

### Proposed additions awaiting an owner decision (74)

* Text (Diagram / Add)
* Image (Diagram / Add)
* Container (Diagram / Add)
* UML class (Diagram / Notation)
* UML sequence (Diagram / Notation)
* UML state (Diagram / Notation)
* UML activity (Diagram / Notation)
* Use case (Diagram / Notation)
* Network (Diagram / Notation)
* Org chart (Diagram / Notation)
* Swimlane (Diagram / Notation)
* Gantt chart (Diagram / Notation)
* Timeline (Diagram / Notation)
* Venn (Diagram / Notation)
* Tree (Diagram / Notation)
* Shape libraries (Diagram / Libraries)
* Search shapes (Diagram / Libraries)
* Custom shapes (Diagram / Libraries)
* Fill (Format / Fill and line)
* Line (Format / Fill and line)
* Shadow (Format / Fill and line)
* Opacity (Format / Fill and line)
* Corner (Format / Fill and line)
* Font (Format / Text)
* Size (Format / Text)
* Colour (Format / Text)
* Alignment (Format / Text)
* Wrap (Format / Text)
* Copy style (Format / Style)
* Paste style (Format / Style)
* Themes (Format / Style)
* Default style (Format / Style)
* Gradient (Format / Effects)
* Sketch look (Format / Effects)
* Straight (Connectors / Route)
* Elbow (Connectors / Route)
* Curved (Connectors / Route)
* Auto-route (Connectors / Route)
* Arrowheads (Connectors / Ends)
* Line style (Connectors / Ends)
* Label (Connectors / Ends)
* Jump lines (Connectors / Ends)
* Connection points (Connectors / Ports)
* Snap to shape (Connectors / Ports)
* Distribute (Arrange / Layout)
* Auto-layout (Arrange / Layout)
* Bring forward (Arrange / Order)
* Send back (Arrange / Order)
* Group (Arrange / Order)
* Lock (Arrange / Order)
* Grid (Arrange / Guides)
* Snap (Arrange / Guides)
* Rulers (Arrange / Guides)
* Layers (Arrange / Guides)
* Bind to data (Data / Bind)
* Data-driven colour (Data / Bind)
* Custom properties (Data / Properties)
* Tooltips (Data / Properties)
* Links (Data / Properties)
* Embed chart (Data / Charts)
* Embed table (Data / Charts)
* Comment (Review / Comments)
* Resolve (Review / Comments)
* Mention (Review / Comments)
* Present mode (Review / Present)
* Slides (Review / Present)
* Share link (Review / Present)
* Export Visio (Export / Export)
* Export draw.io (Export / Export)
* Import draw.io (Export / Import)
* Import Visio (Export / Import)
* Import Lucidchart (Export / Import)
* Import Mermaid (Export / Import)
* Add to report (Export / Report)

### Dialogs opened from here

* **Save diagram** (Unsaved changes; planned). Fields: Diagram name. Buttons: Don’t save, Cancel, Save.
* **Bind to data** (Simple input; planned). Fields: Connection (selector); Object; Field to colour by. Buttons: Cancel, Bind.

## <a id="design-planning-landscape"></a>Landscape

Hosts, databases and links with live status; racks and cloud.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-landscape.html` of the visual specification.

### Tabbed icon bar

**Landscape**

* Add: Host, Database, Link, Bind `DP-LAND-02`
* Overlay: Status `DP-LAND-03`, Drift `DP-LAND-04`, As of
* Generate: From estate `DP-LAND-01`, Profile, Layout

**Deployment**

* Places: Rack `DP-LAND-07`, Cloud location `DP-LAND-07`, Instance type `DP-LAND-07`, Site **[NEW]**
* Devices: Device, Cable **[NEW]**, Power **[NEW]**, Network port **[NEW]**
* Rack: Rack view, Fill level **[NEW]**, Weight and power **[NEW]**

**Drift**

* Resolve: Ignore `DP-LAND-P1`, Keep `DP-LAND-P1`, Add to drawing **[NEW]**, Remove from drawing **[NEW]**
* Report: Drift report **[NEW]**, Schedule **[NEW]**

**Save**

* Save: Save point, Export, Git
* Share (shared section *Share*): Print rack sheet **[NEW]**, Export PDF **[NEW]**, Dashboard tile `DP-LAND-06`

### Proposed additions awaiting an owner decision (12)

* Site (Deployment / Places)
* Cable (Deployment / Devices)
* Power (Deployment / Devices)
* Network port (Deployment / Devices)
* Fill level (Deployment / Rack)
* Weight and power (Deployment / Rack)
* Add to drawing (Drift / Resolve)
* Remove from drawing (Drift / Resolve)
* Drift report (Drift / Report)
* Schedule (Drift / Report)
* Print rack sheet (Save / Share)
* Export PDF (Save / Share)

### Dialogs opened from here

* **Drift overlay choice** (Simple input; planned). Fields: Difference; Ignore; Keep; Add to drawing. Buttons: Cancel, Apply.

## <a id="design-planning-whiteboard"></a>Whiteboard

Free-form drafting before everything is known.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-whiteboard.html` of the visual specification.

### Tabbed icon bar

**Draw**

* Draw: Box, Link, Note, Pen, Image
* Sticky: Sticky note `DP-WB-P1`, Colour **[NEW]**, Vote **[NEW]**
* Shapes: Shapes **[NEW]**, Arrows **[NEW]**, Frames **[NEW]**, Text **[NEW]**

**Promote**

* Promote: Promote `DP-ERD-03`, To model, Name boxes
* Group: Cluster **[NEW]**, Align **[NEW]**

**Collaborate**

* Notes: Comment **[NEW]**, Timer **[NEW]**, Present **[NEW]**
* Share (shared section *Share*): Share **[NEW]**, Export image **[NEW]**

**Save**

* Save: Save point, Export, History

### Proposed additions awaiting an owner decision (13)

* Colour (Draw / Sticky)
* Vote (Draw / Sticky)
* Shapes (Draw / Shapes)
* Arrows (Draw / Shapes)
* Frames (Draw / Shapes)
* Text (Draw / Shapes)
* Cluster (Promote / Group)
* Align (Promote / Group)
* Comment (Collaborate / Notes)
* Timer (Collaborate / Notes)
* Present (Collaborate / Notes)
* Share (Collaborate / Share)
* Export image (Collaborate / Share)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="design-planning-mind-map"></a>Mind map

Branches that link to work, assets, tables and tickets.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-mind-map.html` of the visual specification.

### Tabbed icon bar

**Branch**

* Branch: Branch `DP-MM-01`, Child, Sibling **[NEW]**, Collapse, Delete
* Link: Link, Ticket `DP-MM-02`, Asset `DP-MM-03`, Table
* Notes: Note `DP-MM-04`, Icon **[NEW]**, Priority **[NEW]**, Progress **[NEW]**

**Layout**

* Map: Left right **[NEW]**, Org chart **[NEW]**, Tree **[NEW]**, Fishbone **[NEW]**
* Style: Branch style **[NEW]**, Colour themes **[NEW]**, Boundaries **[NEW]**, Relationships **[NEW]**

**Work**

* Convert: Create work items `DP-MM-06`, To outline **[NEW]**, To Gantt **[NEW]**

**Export**

* Export (shared section *Export*): Outline `DP-MM-05`, SVG, PNG, PDF, Word **[NEW]**, PowerPoint **[NEW]**
* Import (shared section *Import*): Import outline **[NEW]**, Import FreeMind **[NEW]**, Import XMind **[NEW]**

### Proposed additions awaiting an owner decision (19)

* Sibling (Branch / Branch)
* Icon (Branch / Notes)
* Priority (Branch / Notes)
* Progress (Branch / Notes)
* Left right (Layout / Map)
* Org chart (Layout / Map)
* Tree (Layout / Map)
* Fishbone (Layout / Map)
* Branch style (Layout / Style)
* Colour themes (Layout / Style)
* Boundaries (Layout / Style)
* Relationships (Layout / Style)
* To outline (Work / Convert)
* To Gantt (Work / Convert)
* Word (Export / Export)
* PowerPoint (Export / Export)
* Import outline (Export / Import)
* Import FreeMind (Export / Import)
* Import XMind (Export / Import)

### Dialogs opened from here

* **Link branch** (Simple input; planned). Fields: Work item, ticket, asset, table or diagram element. Buttons: Cancel, Link.

## <a id="design-planning-document"></a>Document

Documents, the data dictionary and published pages. Built 28 December 2026: the Markdown editor with live preview, formatting buttons, [[kind:name]] links with broken-link marks, publish as PDF, Word, ODT, HTML and Markdown, and search; Git, images and diagram links are not built.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-document.html` of the visual specification.

### Tabbed icon bar

**Format**

* Text: Bold, Italic, Heading, List, Quote
* Insert: Table, Image `NOT BUILT`, Link `DP-DOC-P1`, Code block, Diagram `NOT BUILT`, Chart **[NEW]**
* Structure: Table of contents **[NEW]**, Footnote **[NEW]**, Page break **[NEW]**

**Link**

* Link: Link, Diagram, Dictionary `DP-DOC-01`, Model
* Notes: Element note `DP-DOC-03`, Comment **[NEW]**

**Dictionary**

* Generate: Data dictionary `DP-DOC-01`, Refresh **[NEW]**, Import descriptions `DP-DOC-02`
* History (shared section *Versions and history*): Description history `DP-DOC-06`, Owners `DP-D5`

**Publish**

* Publish: Publish `DP-DOC-05`, Preview, Git `NOT BUILT`, History
* Output (shared section *Output*): Export PDF, Export Word, Export HTML, Export ODT, Export Markdown, Site **[NEW]**
* Find (shared section *Find*): Search `DP-DOC-07`, Replace **[NEW]**

### Proposed additions awaiting an owner decision (8)

* Chart (Format / Insert)
* Table of contents (Format / Structure)
* Footnote (Format / Structure)
* Page break (Format / Structure)
* Comment (Link / Notes)
* Refresh (Dictionary / Generate)
* Site (Publish / Output)
* Replace (Publish / Find)

### Dialogs opened from here

* **Publish** (Wizard; planned). Fields: Documents; Format; Destination; Preview. Buttons: Cancel, Publish. Reuses section: Export.

## <a id="design-planning-data-dictionary"></a>Data dictionary

Every table and column of a model with what it means, who owns it and how sensitive it is.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-data-dictionary.html` of the visual specification.

### Tabbed icon bar

**Dictionary**

* Model: Choose model `DP-DOC-01`, Refresh, Save the descriptions `DP-DOC-02`
* Show: Find, Not described, Without an owner, With a sensitivity label

**Describe**

* Describe: Description `DP-DOC-02`, Owner `DP-D5`, Sensitivity `DP-D5`
* History (shared section *Versions and history*): Description history `DP-DOC-06`
* Shared: Shared domain `DP-D15`, Suggest columns `DP-D15`

**Database**

* Compare (shared section *Compare*): Choose database, Compare `DP-DOC-01`, Differences `DP-DOC-01`
* Comments: Plan the comments `DP-DOC-02`, Send to review `DP-DOC-02`, Read database comments `DP-DOC-02`

**Publish**

* Publish: Publish `DP-DOC-05`, Search `DP-DOC-07`, Export **[NEW]**

### Proposed additions awaiting an owner decision (1)

* Export (Publish / Publish)

### Dialogs opened from here

No planned dialog recorded for this area.

## <a id="design-planning-screen-mesh-designer"></a>Screen mesh designer

Wireframes of forms and screens, linked to data and to each other.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-screen-mesh-designer.html` of the visual specification.

### Tabbed icon bar

**Screen**

* Add: Screen **[NEW]**, Frame **[NEW]**, Control **[NEW]**, Region **[NEW]**
* Controls: Button **[NEW]**, Text field **[NEW]**, Dropdown **[NEW]**, Checkbox **[NEW]**, Radio **[NEW]**, Tabs **[NEW]**, Grid **[NEW]**, Chart **[NEW]**, Image **[NEW]**, Menu **[NEW]**
* Library: Control library **[NEW]**, Device frames **[NEW]**

**Link**

* Data: Bind to data **[NEW]**, Bind to table **[NEW]**, Show columns **[NEW]**
* Flow: Navigation **[NEW]**, Trigger **[NEW]**, Back **[NEW]**
* Trace: Where used **[NEW]**, Requirements **[NEW]**

**Image**

* Screenshot: Upload screenshot **[NEW]**, Draw region **[NEW]**, Redact **[NEW]**
* Import (shared section *Import*): Import SRF **[NEW]**, Import descriptor form **[NEW]**

**Arrange**

* Layout: Align **[NEW]**, Distribute **[NEW]**, Size **[NEW]**, Constraints **[NEW]**, Auto-layout **[NEW]**
* Responsive: Breakpoints **[NEW]**, Preview size **[NEW]**

**Review**

* Prototype: Click-through **[NEW]**, Share **[NEW]**
* Notes: Comment **[NEW]**, Annotate **[NEW]**
* Export (shared section *Export*): Export PNG **[NEW]**, Export PDF **[NEW]**, Export flow **[NEW]**

### Proposed additions awaiting an owner decision (43)

* Screen (Screen / Add)
* Frame (Screen / Add)
* Control (Screen / Add)
* Region (Screen / Add)
* Button (Screen / Controls)
* Text field (Screen / Controls)
* Dropdown (Screen / Controls)
* Checkbox (Screen / Controls)
* Radio (Screen / Controls)
* Tabs (Screen / Controls)
* Grid (Screen / Controls)
* Chart (Screen / Controls)
* Image (Screen / Controls)
* Menu (Screen / Controls)
* Control library (Screen / Library)
* Device frames (Screen / Library)
* Bind to data (Link / Data)
* Bind to table (Link / Data)
* Show columns (Link / Data)
* Navigation (Link / Flow)
* Trigger (Link / Flow)
* Back (Link / Flow)
* Where used (Link / Trace)
* Requirements (Link / Trace)
* Upload screenshot (Image / Screenshot)
* Draw region (Image / Screenshot)
* Redact (Image / Screenshot)
* Import SRF (Image / Import)
* Import descriptor form (Image / Import)
* Align (Arrange / Layout)
* Distribute (Arrange / Layout)
* Size (Arrange / Layout)
* Constraints (Arrange / Layout)
* Auto-layout (Arrange / Layout)
* Breakpoints (Arrange / Responsive)
* Preview size (Arrange / Responsive)
* Click-through (Review / Prototype)
* Share (Review / Prototype)
* Comment (Review / Notes)
* Annotate (Review / Notes)
* Export PNG (Review / Export)
* Export PDF (Review / Export)
* Export flow (Review / Export)

### Dialogs opened from here

* **Redact regions** (Destructive action; planned). Fields: Regions; The stored screenshot is replaced and cannot be restored. Buttons: Cancel, Redact.
* **Bind control to data** (Simple input; planned). Fields: Connection (selector); Table or query; Column. Buttons: Cancel, Bind.

## <a id="design-planning-cube-designer"></a>Cube designer

Dimensions, measures and aggregations.

Window: icon bar above; Design Navigator on the left; the work in the middle; a drawer on the right; status line below. HTML page: `pages/a-design-planning-cube-designer.html` of the visual specification.

### Tabbed icon bar

**Cube**

* Add: Dimension **[NEW]**, Measure **[NEW]**, Hierarchy **[NEW]**, Perspective **[NEW]**
* Usage: Dimension usage **[NEW]**, Role playing **[NEW]**, Filtered measure **[NEW]**

**Aggregations**

* Plan: Aggregation grid **[NEW]**, Materialize **[NEW]**, Suggest **[NEW]**
* Check (shared section *Check*): Validate **[NEW]**, Preview data **[NEW]**

**Versions**

* Versions (shared section *Versions and history*): Save point, History, Compare
* Status (shared section *Status*): Draft, Accept **[NEW]**

**Exchange**

* Export (shared section *Export*): Export model **[NEW]**, Export SML **[NEW]**
* Use: Open in Analytics **[NEW]**, Query cube **[NEW]**

### Proposed additions awaiting an owner decision (17)

* Dimension (Cube / Add)
* Measure (Cube / Add)
* Hierarchy (Cube / Add)
* Perspective (Cube / Add)
* Dimension usage (Cube / Usage)
* Role playing (Cube / Usage)
* Filtered measure (Cube / Usage)
* Aggregation grid (Aggregations / Plan)
* Materialize (Aggregations / Plan)
* Suggest (Aggregations / Plan)
* Validate (Aggregations / Check)
* Preview data (Aggregations / Check)
* Accept (Versions / Status)
* Export model (Exchange / Export)
* Export SML (Exchange / Export)
* Open in Analytics (Exchange / Use)
* Query cube (Exchange / Use)

### Dialogs opened from here

* **Accept cube version** (Simple input; planned). Fields: Changes against active version; Database changes for review; Approver. Buttons: Cancel, Accept. Reuses section: Status.

Existing dialogs and panels found in the source for this area (1): Cube Advanced (`static/js/cdeadmin_ui/integrations/ddn/CubeAdvancedDialogs.jsx`).

## Requirement traceability

29 of 34 requirement ids in `docs/DESIGN_PLANNING.md` are attached to a control above.

Requirement ids with no control yet. Each needs a control or a note that no bar control applies:

* `DP-LAND-05` Click an element to open its connection, host, asset or alert
* `DP-DOC-04` Markdown documents in the project: edit with preview, link to diagrams, models and dictionary entries, keep in Git
* `DP-SRC-02` Import files into the model, creating or updating physical elements
* `DP-SRC-04` Design-only levels (conceptual, logical, deployment) are kept in the model and never overwritten by files
* `DP-SRC-05` A change plan from the model reaches a database only through Data Developer's compare and deploy

### Control by requirement id

| Requirement | Control (work area / tab / control) |
| --- | --- |
| `BUILT` | Document / Format / Image; Document / Format / Diagram; Document / Publish / Git |
| `DP-D5` | Model designer / Attributes / Description; Model designer / Attributes / Owner; Document / Dictionary / Owners; Data dictionary / Describe / Owner; Data dictionary / Describe / Sensitivity |
| `DP-D6` | Model designer / Layout / Crow foot; Diagram / Diagram / Notation |
| `DP-D15` | Data dictionary / Describe / Shared domain; Data dictionary / Describe / Suggest columns |
| `DP-DOC-01` | Model designer / Generate / Data dictionary; Document / Link / Dictionary; Document / Dictionary / Data dictionary; Data dictionary / Dictionary / Choose model; Data dictionary / Database / Compare; Data dictionary / Database / Differences |
| `DP-DOC-02` | Document / Dictionary / Import descriptions; Data dictionary / Dictionary / Save the descriptions; Data dictionary / Describe / Description; Data dictionary / Database / Plan the comments; Data dictionary / Database / Send to review; Data dictionary / Database / Read database comments |
| `DP-DOC-03` | Document / Link / Element note |
| `DP-DOC-05` | Document / Publish / Publish; Data dictionary / Publish / Publish |
| `DP-DOC-06` | Document / Dictionary / Description history; Data dictionary / Describe / Description history |
| `DP-DOC-07` | Document / Publish / Search; Data dictionary / Publish / Search |
| `DP-DOC-P1` | Document / Format / Link |
| `DP-ERD-01` | Model designer / Model / Level |
| `DP-ERD-02` | Model designer / Files / Import; Model designer / Files / Import DDL |
| `DP-ERD-03` | Whiteboard / Promote / Promote |
| `DP-ERD-04` | Model designer / Model / Entity |
| `DP-ERD-05` | Model designer / Versions / Naming standards; Model designer / Versions / Waive |
| `DP-ERD-06` | Model designer / Versions / Save point |
| `DP-ERD-07` | Model designer / Generate / Change plan |
| `DP-ERD-08` | Model designer / Files / Export PNG; Model designer / Layout / Tidy; Diagram / Export / Export SVG |
| `DP-ERD-09` | Model designer / Files / From database |
| `DP-LAND-01` | Landscape / Landscape / From estate |
| `DP-LAND-02` | Landscape / Landscape / Bind |
| `DP-LAND-03` | Diagram / Data / Live status; Landscape / Landscape / Status |
| `DP-LAND-04` | Landscape / Landscape / Drift |
| `DP-LAND-06` | Landscape / Save / Dashboard tile |
| `DP-LAND-07` | Landscape / Deployment / Rack; Landscape / Deployment / Cloud location; Landscape / Deployment / Instance type |
| `DP-LAND-P1` | Landscape / Drift / Ignore; Landscape / Drift / Keep |
| `DP-MM-01` | Mind map / Branch / Branch |
| `DP-MM-02` | Mind map / Branch / Ticket |
| `DP-MM-03` | Mind map / Branch / Asset |
| `DP-MM-04` | Mind map / Branch / Note |
| `DP-MM-05` | Mind map / Export / Outline |
| `DP-MM-06` | Mind map / Work / Create work items |
| `DP-SRC-01` | Model designer / Generate / Generate SQL |
| `DP-SRC-03` | Model designer / Generate / Compare to database |
| `DP-WB-P1` | Whiteboard / Draw / Sticky note |
| `NOT` | Document / Format / Image; Document / Format / Diagram; Document / Publish / Git |
