# BI module review mockups

Open [index.html](index.html). Draft for owner review, 2026-11-29; nothing here is approved.

* Mockups are static HTML with fixture data, drawn in the Data Navigator's layout, tokens and dialog style.
  They show regions, controls and wording, not working functions. Icons are stand-ins; each control's tooltip
  names the registry icon key it would use, and proposed new icons are listed in `../../bi_ui_specification.rst`.
* Licence: the stand-in icon glyphs in `mockkit.py` were drawn for this project and are PostgreSQL-licensed. The
  proposed production icons (`../../bi_ui_specification.rst` section 9) have not been created yet; when they are,
  they are original work under the same licence, or their source and licence are recorded first.
* `14-tib-sheet.html` is generated from `spec_data.py`, the same data the specification's tables came from.
* `python3 build_mockups.py` rebuilds every page (`mockkit.py` holds the shared shell). After a design change,
  update `spec_data.py`; the specification tables were generated from it once and now need the same edit by hand.
* Documents: `../../bi_ui_design_definition.rst`, `../../bi_ui_donor_review.rst`, `../../bi_ui_specification.rst`.
