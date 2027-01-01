# The project website

The pages in this folder are made by a program. Do not edit them by hand.

| To change | Edit | Then run |
| --- | --- | --- |
| The words on a page | `tools/website/pages/<page>.html` | `python3 tools/website/build.py` |
| A translation | `tools/website/languages/<language>.json` | the same |
| A diagram drawn by Studio | `website/assets/diagrams/<name>.sbnd` | `PYTHONPATH=web .venv/bin/python tools/website/diagrams.py`, then `build.py` |
| The menus, the header and the footer | `tools/website/build.py` | the same |
| The colours and the layout | `website/assets/site.css` | nothing |
| The status report (`status/`) | the records in `tools/status_report/` | `make status-report` ([how it works](../docs/STATUS_REPORT.md)) |
| A picture | `docs/screenshots/` | `python3 tools/sync_doc_images.py` |

* When an English text changes, its translations are missing until they are written again. `python3 tools/website/build.py --missing fr` prints
  what French still needs, and `--check` fails while anything is missing.
* `tools/tests/test_website.py` checks the links, the languages, the contrast of every colour scheme, and that no page loads anything from another site.
* The pages open straight from the disk. Add `?theme=forest` or `?lang=ja` to an address to see one combination.

Only the status report says how far the program is. Do not write figures, percentages or "does not work yet" on any other page: they grow old, and a
test refuses the figures.

## Design

The site follows the design system published on the ScratchBird Notation website: the same eight colour schemes and "Follow this computer", the same
17 languages, type and spacing steps, widths and page layouts. The style sheet, the script and the generator were written for this project, because
the notation site's own files are under the GPL and everything made here is under the PostgreSQL Licence. Both sites have the same address, so this
one reads the language and colours chosen there when none were chosen here. It never changes them.

AI made the translations and no person has checked them. Every translated page says so.

Inter and the two Noto Sans fonts are under the SIL Open Font License 1.1. Their licence texts are beside them in `assets/fonts/`.

## Publishing

`tools/publish_website.sh` publishes the committed `website/` folder to the `gh-pages` branch. It needs a clean `master` that has been pushed. GitHub
Pages must stay set to the root of `gh-pages`. The former pages `whats-in-alpha-400.html` and `status.html` stay as redirects, because others link to them.

Never add passwords, test data or generated manuals to this folder.

## Marks

The files in `assets/brand/` are exact exports from the owner's `ScratchBirdLogos.svg`, first made by the notation project at revision `babd5f8a`; the
ICO files came with `92daf754`. The file name `scratchrobin` is the mark of ScratchBird Studio, `scratchbird` that of the engine, `ddn` that of the
notation, `scratchweaver` that of ScratchBird Collaboration, and `opensource` that of the open-source projects. Each `-dark.svg` is for dark surfaces. Replace both files
together when the artwork changes. Each `.ico` holds seven sizes from 16 to 256 pixels.
