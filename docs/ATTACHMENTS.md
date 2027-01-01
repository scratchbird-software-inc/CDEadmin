# Attachments: a shared capability for every module

**Status: draft specification, 3 December 2026. Direction from the owner; size limit, storage and Git decided on 3 December 2026; the remaining details are proposed, not yet approved.**

*Documentation last reviewed: 6 December 2026, for Alpha 0.4 (in preparation, not yet released). Written 3 December 2026.*

Owner, 3 December 2026: photos should attach to items ("many times a photo has been a godsend when explaining things to a remote tech"), and the capability should be **shared by every module** and should **support attaching any kind of document or image**: for example, a system may have its user-manual PDFs attached, or a link to a drivers page.

## Refresh, 6 December 2026

Checked against the code; no row changed state.

* **Section 6 "What is built" confirmed:** `design_store/attachments.py` has `AttachmentService` (add_file, add_link, replace_file, list, get, read_file, history, events, usage, remove, set_sensitive, record_link_check), the deny list (`program_reason`), `sniff_media_type`, `clean_link`; `design_store/schema.py` has `SCHEMA_VERSION = 5`, `MAX_ATTACHMENT_BYTES = 50 * 1024 * 1024`, tables `attachment_event` and the table-level 50 MiB check; exported from `design_store/__init__.py`; tests in `tools/tests/test_attachments.py` (22 test functions; not re-run).
* **"Not built yet" confirmed:** nothing outside `design_store/` imports `AttachmentService` (no routes, no UI, no module integration); `attachment.attach`, `attachment.remove` and `attachment.sensitive.view` appear only in `docs/PERMISSION_REGISTER.md` as "Proposed", in no code; no EXIF handling, search or where-used code in `attachments.py` (`usage` returns bytes per owner, not where-used, so AT-14 is not built); no reader of `attachment_event` and no producer of journal entries from it (the journal has no attachment kind producer, `design_store/activity_journal.py`).
* **Section 3 table, Project Manager row** "To be aligned with this document": still true; `work_store/` does not use attachments (`work_store/asset_fields.py` says the file kind is not offered). Health Reporter row "Drawn in the approved mockups": checked in the second pass (host detail Attachments tab, Attach on Status, group views and acknowledge; not on the downtime mock-up although HR-ATT-04 names downtimes); no Health Reporter code calls `AttachmentService`, and Health Reporter itself has only a configuration reader (`docs/HEALTH_REPORTER.md` refresh section).
* **Section 5 open decisions:** unchanged, owner matters.

## 1. Decisions

| ID | Decision |
| --- | --- |
| AT-D1 | **One attachment capability for all modules**, with one set of rules, one viewer and one place to manage attachments. A module declares which of its items accept attachments; it does not build its own. |
| AT-D2 | **Three kinds:** an **image** (photo, screenshot, diagram), a **document** (PDF, Word, spreadsheet, text, Markdown and similar) and a **link** (a web address with a title and a note, for example a vendor drivers page). |
| AT-D3 | **Attachments are never executed and never leave Studio automatically.** Opening one is the person's action; sending one anywhere (e-mail, notification, export, report) is a separate, chosen step. Outward effects stay off by default. |
| AT-D5 | **Limit: 50 MB per attachment** (owner, 2026-12-03). Built as **50 MiB** (52,428,800 bytes), the same unit as the 16 MiB screenshot cap. |
| AT-D6 | **Stored in the existing content-addressed blob table** of the design store (`asset_blob` in `designs.fdb`, SHA-256), not in a separate attachment store (owner, 2026-12-03). |
| AT-D8 | **Attachments are different from screenshots** (owner, 2026-12-03): the 16 MiB blob cap in `AGENTS.md` (2026-11-10) stays for screen-mesh screenshots; attachments carry their own **50 MB** limit in the same table. The two limits do not affect each other. |
| AT-D7 | **Attachments are not kept in Git** (owner, 2026-12-03). There is no per-project option to include them. |
| AT-D4 | **Attachments belong to the item**, follow the item's permissions, and are included when the item is exported, so leaving Studio is never a risk (as for PM-AST-05). |

## 2. Requirements

| ID | Requirement | Note |
| --- | --- | --- |
| AT-01 | An item can have **any number of attachments**, shown as a list or as thumbnails, in a standard Attachments tab and card | The same control in every module |
| AT-02 | **Attach** by choosing a file, pasting, or dragging in; a link by pasting an address | Each attachment has a title, a note, who added it and when |
| AT-03 | **Images** show as thumbnails and open full size with their caption; the date taken is shown if the file holds it | **Proposed:** offer to remove location data from a photo when it is attached |
| AT-04 | **Documents** show their name, type and size and open in a built-in viewer where one exists (PDF, images, text, Markdown), otherwise save or open in the system's own application by the person's choice | Which types have a built-in viewer is open (section 5) |
| AT-05 | **Links** show their title and address; Studio does **not** fetch a link by itself. A "Check link" action on request reports reachable, moved or not found; until then the state is *not checked* | A link is data, not a command |
| AT-06 | **Other file types** are accepted, except a default deny list of programs and scripts that an administrator can change | Reason: an attachment must never be a way to run code |
| AT-07 | **Replace** an attachment with a newer file keeping the earlier version, and **remove** it (owner or administrator); both are recorded in the activity journal | |
| AT-08 | **Size limit: 50 MB per attachment** (AT-D5), shown to the user before attaching; an administrator may set a lower limit and a total per item | A higher limit is not offered |
| AT-09 | **Stored in the design store's content-addressed blob table** (AT-D6; the same file attached twice is kept once), **not in SBN text and not in Git** (AT-D7) | The 16 MiB cap in `AGENTS.md` is for screenshots only (AT-D8); the table must apply the limit by use (screenshot or attachment) |
| AT-10 | A **sensitive** flag on any attachment hides it from roles without the permission and leaves it out of reports and exports unless chosen | For example a server-room photo or a screen showing names |
| AT-11 | Permission to **view**, **attach** and **remove** follows the item's permission, with attach and remove separable | Per module roles (PM-D6, HR-D9) |
| AT-12 | **Search** attachments by title, note and file name from the module's own search; text inside documents is not searched in 0.4 | |
| AT-13 | **Use in other places:** an attachment can be linked from a comment, an acknowledgement, a downtime, an incident, a report (Reporting image block) or a runbook; the link names the attachment and shows its date | A report never includes an attachment without the author choosing it |
| AT-14 | **Show where used:** an attachment shows which items link to it | |

## 3. Where it is used

| Module | Items that accept attachments | State |
| --- | --- | --- |
| Health Reporter | Hosts, services, groups, every level of the containment hierarchy, comments, acknowledgements, downtimes (HR-ATT-01 to 07, `docs/HEALTH_REPORTER.md` section 5.10) | Drawn in the approved mockups: host detail has an Attachments tab and the Status, group views and acknowledge mock-ups an Attach action (`docs/en_US/design_assets/health_reporter/11-host-detail.html` and others; the downtime mock-up `16-control-downtime.html` does not show it). No code uses attachments (6 December 2026) |
| Project Manager | Assets (PM-AST-10), incidents, work items, runbooks, releases | To be aligned with this document |
| Design & Planning | Landscape elements, models, documents | Proposed |
| Data & Engine Manager | Registered connections and servers (for example a manual or a runbook for a database) | Proposed |
| Data Developer | Deployments and environments (for example an approval document) | Proposed |
| Reporting | Uses attachments as image blocks and as report attachments (AT-13) | Proposed |

Analytics jobs and dashboards are not listed: a job's content is its own SBN, and outward sharing there follows the Analytics delivery rules.

## 4. Example

A database host `db-host-3` carries: a photo of the rack front, a photo of the cabling, a photo of its asset label, the server's user manual as a PDF, and a link to the vendor's drivers page. A remote technician opens the host, sees the photos as thumbnails and the manual and the link in the list beside them, and no file is fetched or sent anywhere until someone chooses to.

## 5. Decisions

**Answered by the owner, 3 December 2026**

1. **Size limit:** 50 MB per attachment (AT-D5).
2. **Where the files live:** the existing content-addressed blob table (AT-D6).
3. **Git:** attachments stay out of Git (AT-D7).

4. **Blob cap:** screenshots keep 16 MiB; attachments have their own 50 MB limit in the same table (AT-D8). `AGENTS.md` is unchanged.

**Needs the owner**

* **Size of the store.** Many 50 MB manuals can grow `designs.fdb` quickly: whether the table needs its own quota and a way to see what is using the space.

**Still open (proposed values in the requirements above)**

5. **Built-in viewers:** images, PDF and text built in (proposed); everything else saved or opened in the system's own application.
6. **Deny list** of program and script types, and who may change it.
7. **Location data in photos:** offer removal at attach time (proposed), or always remove?
8. **Link checking:** only on request (proposed), or an optional scheduled check?
9. **Scanning:** whether a malware-scan hook is offered for attached files.
10. **Remote use:** attaching a photo from a phone while someone is at the rack (through the dashboard server or a mobile view) is wanted but not designed.

## 6. What is built (3 December 2026)

**The backend** (`web/pgadmin/cdeadmin/design_store/attachments.py`, schema version 5; tests in `tools/tests/test_attachments.py`):

* **Kinds** image, document, file and link (AT-02); the kind comes from what the bytes are, not the file name, so a program renamed to `.png` is not shown as a picture.
* **Limit** 50 MiB per file (AT-D5). The design store's blob table keeps one table-level ceiling of 50 MiB; screenshots still stop at 16 MiB in code (AT-D8). A store made before this change is upgraded when it is opened (the old 16 MiB check is replaced) and keeps its data. The limit can be lowered by an administrator, never raised; an optional total per item.
* **Deny list** (AT-06): program and script extensions, and programs recognised by their bytes (Windows, Linux, macOS, scripts, shortcuts). The list is a parameter so an administrator can change it; the bytes check stays.
* **Links** (AT-05): http and https only; stored, never fetched. The state is *not checked* until a person asks; the service records the result of a check but does not make the request.
* **Same file twice** is stored once (AT-D6). **Replace** keeps the earlier version; **remove** keeps the record with who and when (AT-07). Every change is an event (`attachment_event`) for the activity journal.
* **Sensitive** attachments are left out of a list and refused on read unless the caller says it may see them (AT-10). The caller makes the permission check (AT-11); the service takes the answer and defaults to the safe one.
* An item is named by an **owner kind** (module and item, for example `hr.host`, `pm.asset`) and an **owner id**; any module can attach to its own items without changes here.

**Not built yet** (each needs the interface or another foundation):

* The routes, the Attachments tab and card, drag-and-drop, paste, and the viewers (AT-01, AT-03, AT-04).
* The permission keys (`attachment.attach`, `attachment.remove`, `attachment.sensitive.view`, `docs/PERMISSION_REGISTER.md`) and the administrator setting for the deny list (open decision 6).
* The "Check link" request itself (an outward action under the register, OE-27).
* Removing location data from a photo (AT-03, proposed), full-text search (AT-12), the "where used" view (AT-14), including attachments in an item's export (AT-D4), and a way to delete file bytes that no attachment refers to any more.
* Journal integration (F4): the events are stored; nothing reads them yet.

## 7. Routes and panel built (27 December 2026)

The first module integration, Health Reporter, now exists end to end.

* **Routes** (`web/pgadmin/cdeadmin/attachments_api/`), `/cdeadmin/attachments`: list (`GET`), attach a file (`POST /file`, multipart), attach a link (`POST /link`), the file itself (`GET /<id>/file`), remove (`DELETE /<id>`), mark sensitive (`POST /<id>/sensitive`). A module opts in with `register_owner(kind, exists, can_view)`; an unregistered kind, or an item that does not exist, is refused.
* **Rules kept (AT-D3, AT-06, AT-10, AT-11):** a program is refused by its bytes whatever it is called; a link must be http or https and is never fetched ("not checked" is shown); an **image of a safe type** (PNG, JPEG, GIF, WebP) is served inline and **everything else is a download** with `nosniff` and a sandboxing `Content-Security-Policy`, so a stored file can never run as a page (SVG and HTML are downloads); sensitive attachments are absent from lists and refused on read without `attachment.sensitive.view`; attaching, removing and viewing sensitive ones are three separate permissions (`attachment.attach`, `attachment.remove`, `attachment.sensitive.view`; the keys are still proposals).
* **Panel** (`cdeadmin_ui/attachments/AttachmentsPanel.jsx`): thumbnails for photos, a list for documents and links, attach a file or a link with a title, note and sensitive flag, remove with a second click, mark sensitive, and the host's refusal shown in the page. Shared: a module passes an owner kind and id.
* **Health Reporter:** hosts, services, host groups and service groups accept attachments (`hr.host`, `hr.service`, `hr.hostgroup`, `hr.servicegroup`; the owner id is the object key or group name). The detail of a chosen host or service shows the panel; the Photo and Document controls in Handle open the attach form.
* **Still not built:** paste and drag-in (AT-02), the date a photo was taken and removal of location data (AT-03), built-in viewers for PDF and text (AT-04), the "Check link" request (AT-05), replace with history in the panel (AT-07), search (AT-12), linking an attachment from a comment, acknowledgement or downtime (AT-13, HR-ATT-04), where-used (AT-14), the administrator's deny list and total-per-item limit settings, attachments in an item's export (AT-D4), journal integration, and group-level attachment display on the group views. Not seen in the running application.
