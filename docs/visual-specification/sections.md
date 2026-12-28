# Shared sections

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). Generated from the visual specification data; do not edit by hand (see [README](README.md)).*

A section is a reusable UI building block used by many module tabs. Its behaviour is the same wherever it appears in a module; only the declared variants (axes) differ, such as an export destination of file, e-mail or printer. Each module specification refers to a section by name instead of redefining it.


## Export

Write the current content out as a file, an e-mail attachment, a print job or a folder copy.

**Behaviour.** One Export button opens the shared export dialog; the format buttons are shortcuts. Destination changes the next step (file name, recipients, printer, folder) and nothing else.

**Variants.** Format: PDF, Word, ODT, Excel, ODS, CSV, JSON, SQL, HTML, Markdown, SVG, PNG. Destination: File, E-mail, Printer, Folder.

**Used in** (15): Project Manager / Plan / Share; Project Manager / Assets / Data; Project Manager / Import assets / Report; Reporting / Report editor / Export; Reporting / Library / Exchange; Health Reporter / Status map / Share; Health Reporter / Import and export / Export; Design & Planning / Diagram / Export; Design & Planning / Mind map / Export; Design & Planning / Screen mesh designer / Review; Design & Planning / Cube designer / Exchange; Data & Engine Manager / Data viewer / Transfer; Data & Engine Manager / Import and export / Transfer; Data & Engine Manager / Version currency / Report; Analytics / Dashboard viewer / Share and export.

## Import

Bring content in from a file or another tool through a mapping step.

**Behaviour.** Choose, map, preview, import; always with a report of what was not imported and an undo.

**Variants.** Source: File, Another tool, Connection, Clipboard. Engine: Six engines.

**Used in** (8): Project Manager / Assets / Data; Reporting / Library / Exchange; Health Reporter / Import and export / Import; Design & Planning / Diagram / Export; Design & Planning / Mind map / Export; Design & Planning / Screen mesh designer / Image; Data & Engine Manager / Data viewer / Transfer; Data & Engine Manager / Import and export / Transfer.

## Compare

Put two versions, files or databases side by side and carry chosen differences.

**Behaviour.** Always shows a difference list first; carrying a difference only builds a plan, it never applies it.

**Variants.** Sides: Live to live, Live to files, Files to files, Versions. Engine: Six engines.

**Used in** (12): Project Manager / Plan / Show; Project Manager / Incident report / Review; Project Manager / Systems checks / Access review; Reporting / Report editor / Report; Health Reporter / Configure / Exchange; Data Developer / Compare / Compare; Design & Planning / Model designer / Generate; Design & Planning / Compare and change plan / Compare; Design & Planning / Data dictionary / Database; Data & Engine Manager / Object editor / Design; Data & Engine Manager / SQL editor / Results; Analytics / Display editor / Chart types.

## Share

Give other people access to, or a link to, this item.

**Behaviour.** Sharing shows who gains access before anything is saved.

**Variants.** Scope: People, Group, Public link.

**Used in** (8): Project Manager / Handover log / Analyse; Reporting / Library / Exchange; Data Developer / Pipelines / Layout; Design & Planning / Landscape / Save; Design & Planning / Whiteboard / Collaborate; Data & Engine Manager / Connections / Exchange; Data & Engine Manager / SQL editor / Tune; Analytics / Dashboard viewer / Share and export.

## Schedule

Run something on a timetable or when an event happens.

**Behaviour.** Always shows the next runs and the last result, and can be paused without deleting.

**Variants.** Trigger: Time, Event. Destination: E-mail, Folder, Printer.

**Used in** (9): Project Manager / Work items / Plan; Reporting / Schedules / Schedule; Health Reporter / Control / Downtime; Data Developer / Deploy / Promote; Data Developer / Test data / Report; Data Developer / Pipelines / Pipeline; Data Developer / Streaming / CDC; Data & Engine Manager / Server administration / Maintain; Data & Engine Manager / Version currency / Report.

## Find

Search within the current content and keep useful filters.

**Behaviour.** Search is live; saved filters are personal unless shared.

**Variants.** Scope: This view, This item, Everywhere.

**Used in** (5): Project Manager / Work items / View; Reporting / Library / Find; Design & Planning / Document / Publish; Data & Engine Manager / SQL editor / Edit; Data & Engine Manager / Server administration / Server.

## Versions and history

Show earlier saved states, compare them and restore one.

**Behaviour.** Restoring creates a new version; nothing is overwritten.

**Variants.** Subject: Design, Report, Query, Record.

**Used in** (8): Project Manager / Assets / Dates and history; Health Reporter / Status / Detail; Design & Planning / Model designer / Versions; Design & Planning / Document / Dictionary; Design & Planning / Data dictionary / Describe; Design & Planning / Cube designer / Versions; Data & Engine Manager / Backup and restore / Backup; Analytics / Dashboard designer / Design.

## Attach

Attach a file, photo or link to the item.

**Behaviour.** Attachments are stored in the local store, marked sensitive on request and never leave Robin automatically.

**Variants.** Kind: File, Photo, Link.

**Used in** (5): Project Manager / Work items / Work; Project Manager / Assets / Dates and history; Project Manager / Handover log / Log; Health Reporter / Status / Handle; Health Reporter / Configure / People.

## Send

Send the result to people, with a review step before anything leaves.

**Behaviour.** The send step lists exactly what will be sent and to whom, and flags sensitive content.

**Variants.** Destination: E-mail, Folder, Printer, Network share.

**Used in** (3): Project Manager / Incident report / Send; Reporting / Send / Send; Health Reporter / Reports / Deliver.

## Arrange

Order, align and lay out items on a canvas or in a list.

**Behaviour.** Layout commands act on the selection; Tidy acts on all and never moves pinned items.

**Variants.** Surface: Canvas, List, Page.

**Used in** (6): Project Manager / Work items / View; Project Manager / Plan / Edit; Project Manager / Assets / Grid; Reporting / Template designer / Sections; Design & Planning / Model designer / Layout; Analytics / Job workspace / Displays.

## Columns

Choose, order and format the columns of a grid.

**Behaviour.** Column choices are per view and saved with it.

**Variants.** Surface: Grid, Report table.

**Used in** (5): Project Manager / Import assets / Mapping; Design & Planning / Model designer / Attributes; Data & Engine Manager / Object editor / Design; Data & Engine Manager / Data viewer / View; Analytics / Query builder / Build.

## Check

Validate the current item before it is saved, approved or sent.

**Behaviour.** A check lists problems with a way to open each one; it changes nothing.

**Variants.** Subject: Template, Model, Report, Query, Plan. Engine: Six engines.

**Used in** (17): Project Manager / Assets / Checks; Project Manager / Import assets / Clean; Reporting / Template designer / Template; Reporting / Report editor / Review; Reporting / Send / Send; Reporting / Schedules / Schedule; Health Reporter / Configure / Logic; Health Reporter / Import and export / Import; Data Developer / Source control / Review; Data Developer / Deploy / Safeguards; Data Developer / Migrations / Edit; Data Developer / Pipelines / Quality; Data Developer / Streaming / Replication; Data Developer / Environments / Environments; Design & Planning / Cube designer / Aggregations; Data & Engine Manager / Environments / Environments; Analytics / Display editor / Query.

## Status

Move an item through WIP, DRAFT, PENDING and APPROVED.

**Behaviour.** An approved item is frozen; a new revision starts at WIP.

**Variants.** Subject: Job, Template, Design, Report.

**Used in** (7): Project Manager / Incident / Incident; Project Manager / Incident / Communicate; Reporting / Template designer / Template; Health Reporter / Configure / Exchange; Health Reporter / Import and export / Exchange; Design & Planning / Cube designer / Versions; Analytics / Job workspace / Job.

## Output

Produce a printable or file result of the current item.

**Behaviour.** Same preview first, whichever destination.

**Variants.** Destination: PDF, Printer, File, E-mail.

**Used in** (5): Project Manager / Incident report / Output; Reporting / Template designer / Run; Health Reporter / Reports / Deliver; Design & Planning / Document / Publish; Data & Engine Manager / Dashboard / Share.
