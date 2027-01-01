# Interface languages

Owner direction, 2026-12-17: one standard for languages across ScratchBird Studio and SBN.

- **One list.** `web/pgadmin/static/js/cdeadmin_ui/i18n/languages.json` holds every interface language. Python reads it through `pgadmin/utils/locales.py`
  (`config.LANGUAGES` is built from it) and JavaScript through `cdeadmin_ui/i18n/locales.js`. Add or remove a language there and nowhere else.
- **BCP 47 codes.** `en`, `zh-Hans`, `zh-Hant`, `cs`, `fr`, `de`, `id`, `it`, `ja`, `ko`, `pl`, `pt-BR`, `ru`, `es`, `sv`. Older spellings (`pt_BR`, `zh_Hans_CN`,
  `zh_Hant_TW`, `zh_TW`, `pt`) are read and mapped to the code; nothing writes them. Saved preferences in the old spelling keep working. The only underscore names left
  are the Babel folders under `web/pgadmin/translations/` (the `gettext` field), which are file names.
- **Same list as SBN.** The codes are SBN's. `tools/tests/test_languages.py` fails if the list and the vendored SBN language pack
  (`ddn-languages-index.json`) differ. A language change in the shell is passed to the SBN tools through the reader's saved choice (`ddn.language.v1`).
- **Review state.** `review` is `source` (English), `unreviewed` or `reviewed`. No review by a person is recorded in this repository for any translation, so all 14
  are `unreviewed`; set `reviewed` only with a named reviewer and date in the same change.
- **Not translated:** a diagram's own text belongs to its file (SBN). The gantt month names follow the file's `language` setting.
