# BI module review mockups

Open [index.html](index.html). Approved by the owner as design guidance, 2026-12-01 (the original pages 01 to 14 were drawn 2026-11-29; the job layer pages 15 to 23 on 2026-12-01).

* Mockups are static HTML with fixture data, drawn in the Data Navigator's layout, tokens and dialog style.
  They show regions, controls and wording, not working functions. Icons are stand-ins; each control's tooltip
  names the registry icon key it would use, and proposed new icons are listed in `../../analytics_ui_specification.rst`.
* Licence: the stand-in icon glyphs in `mockkit.py` were drawn for this project and are PostgreSQL-licensed. The
  proposed production icons (`../../analytics_ui_specification.rst` section 9) have not been created yet; when they are,
  they are original work under the same licence, or their source and licence are recorded first.
* `14-tib-sheet.html` is generated from `spec_data.py`, the same data the specification's tables came from.
* `python3 build_mockups.py` rebuilds every page (`mockkit.py` holds the shared shell). After a design change,
  update `spec_data.py`; the specification tables were generated from it once and now need the same edit by hand.
* Documents: `../../analytics_ui_design_definition.rst`, `../../analytics_ui_donor_review.rst`, `../../analytics_ui_specification.rst`.

* The navigator tree and the tabbed icon bar follow the running Data Navigator (owner review, 2026-12-01): 30 px rows, one
  20 px column per depth, 16 px circled toggles, rounded elbow connectors, full-width selected row, icon-only buttons in
  captioned groups. In the mockups the tree works: click a toggle to expand or collapse, click a row to select it.
  `build_job_mockups.py` adds the job-layer pages (15 to 23) and `build_fr.py` the French copies in `fr/`.

* **Analytics module pages 24 to 32** (approved specification `docs/ANALYTICS_MODULE.md`, 2026-12-02): `build_analytics_mockups.py` draws pages
  24 to 31 (Library over jobs, query builder stages and windows, dashboard grid designer, Deliver alerts and embeds, Share, Monitor) and
  `mockup_fr_analytics.py` holds their French strings. Page 32 and `analytics_traceability.md` are **generated** from the specification by
  `tools/generate_analytics_traceability.py` (decision AD-13): never edit them by hand; run
  `python3 tools/generate_analytics_traceability.py --check` to see whether they are up to date. Rebuild order:
  `build_mockups.py`, `build_job_mockups.py`, `build_analytics_mockups.py`, then `build_fr.py`.
