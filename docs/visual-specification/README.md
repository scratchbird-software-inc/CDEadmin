# Visual specification (text form)

*Documentation last reviewed: 28 December 2026, for Alpha 0.4 (in preparation, not yet released). New document, written that day.*

The visual specification is a set of linked pages for non-technical reviewers: for every module, each **work area** (a screen such as an engine dashboard or a SQL editor), its **tabbed icon bar**, the **shared sections** it reuses and the **dialogs** it opens, with the existing dialogs found in the source and the icons each control needs. This folder is its text form, so that everything on the pages is also documented in the repository and reviewable in Git.

## Order of authority

1. **The module specifications** (`docs/PROJECT_MANAGER.md`, `REPORTING.md`, `HEALTH_REPORTER.md`, `DATA_DEVELOPER.md`, `DESIGN_PLANNING.md`, `DATA_ENGINE_MANAGER.md`, `ANALYTICS_MODULE.md`, `USER_DASHBOARD.md`) own the requirements and their ids. A control tagged with a requirement id implements that requirement.
2. **These files** say where each requirement appears on a screen. They add nothing to the contract by themselves.
3. A control marked **[NEW]** is a proposal from the visual review (logically needed, or present in current commercial products). It becomes a requirement only when the owner accepts it and it is written into the module specification with its own id. Until then it is listed under *Proposed additions awaiting an owner decision*.
4. The unified UI design (`docs/en_US/ui_unified_design.rst`) and the UI standard (`docs/en_US/ui_standard.rst`) govern how a screen is built; where a planned or existing dialog does not follow them, the dialogs file and the findings below say so.

## Files

| File | Contents |
| --- | --- |
| [project-manager.md](project-manager.md) | Project Manager: 14 work areas, 376 controls, 115 proposed additions; requirement ids with a control: 29 of 29 |
| [reporting.md](reporting.md) | Reporting: 5 work areas, 263 controls, 163 proposed additions; requirement ids with a control: 13 of 13 |
| [health-reporter.md](health-reporter.md) | Health Reporter: 8 work areas, 220 controls, 75 proposed additions; requirement ids with a control: 55 of 71 |
| [data-developer.md](data-developer.md) | Data Developer: 9 work areas, 237 controls, 88 proposed additions; requirement ids with a control: 30 of 31 |
| [design-planning.md](design-planning.md) | Design & Planning: 10 work areas, 379 controls, 213 proposed additions; requirement ids with a control: 29 of 34 |
| [data-engine-manager.md](data-engine-manager.md) | Data & Engine Manager: 13 work areas, 298 controls, 120 proposed additions; requirement ids with a control: 43 of 64 |
| [analytics.md](analytics.md) | Analytics: 8 work areas, 283 controls, 114 proposed additions; requirement ids with a control: 0 of 149 |
| [user-dashboard.md](user-dashboard.md) | User Dashboard: 2 work areas, 35 controls, 23 proposed additions; requirement ids with a control: n/a |
| [sections.md](sections.md) | The 14 shared sections, their behaviour, variants and where each is used |
| [dialogs.md](dialogs.md) | 124 planned dialogs and 160 existing dialogs and panels |
| [icons.md](icons.md) | How icons are supplied and which control names share an icon by suggestion |

Totals: 69 work areas, 2091 controls, 911 proposed additions.

## How to keep the two forms in step

* Change a requirement: edit the module specification first, then the visual specification data, then regenerate. A requirement with no control is listed in the module's *Requirement traceability* section; fix it by adding a control or by recording that no bar control applies.
* Accept a proposed addition: write it into the module specification with an id, tag the control with that id in the data (`data/full_bars.mjs`) and regenerate; the **[NEW]** mark goes away.
* Add a dialog: add it to `data/dialogs_planned.mjs` (kind, fields, buttons, the sections it reuses and any existing file it replaces) and regenerate.
* Retire a document or control: remove it from the data and regenerate; do not edit the generated files.

## Where the source and generator are

The HTML pages, their data files and the generators are kept outside the repository, in `/home/dcalford/SandBox/temp-workarea/icon-review/` (data in `data/`, intermediates in `build/`, pages in `pages/`). Regenerate everything, HTML and these files, from the repository root:

```
.venv/bin/python /home/dcalford/SandBox/temp-workarea/icon-review/make_review.py
```

Because the data lives outside Git, these generated files are the repository's durable record of it; they are committed with each regeneration. Rule changes to the data should be reviewed here as a diff.
