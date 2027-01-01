"""The interface languages: one list (BCP 47 codes), every consumer agrees with it, and it agrees with the SBN language pack."""

import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'web'))

from pgadmin.utils import locales  # noqa: E402

WEB = os.path.join(ROOT, 'web')
CATALOGS = os.path.join(WEB, 'pgadmin', 'static', 'js', 'cdeadmin_ui', 'i18n', 'ui_catalogs.json')
DDN_INDEX = os.path.join(WEB, 'pgadmin', 'static', 'vendor', 'ddn', 'current', 'modular', 'ddn-languages-index.json')
BCP47_SHAPE = __import__('re').compile(r'^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2})?$')


class LanguageList(unittest.TestCase):
    def test_every_code_is_bcp47_and_unique(self):
        codes = locales.codes()
        self.assertEqual(len(codes), len(set(codes)))
        for code in codes:
            self.assertRegex(code, BCP47_SHAPE)
            self.assertNotIn('_', code)

    def test_review_state_is_recorded_for_every_language(self):
        for row in locales.languages():
            self.assertIn(row['review'], ('source', 'unreviewed', 'reviewed'), row['code'])
            self.assertEqual(row['review'] == 'source', row['code'] == 'en')

    def test_config_languages_come_from_the_list(self):
        import config
        self.assertEqual(config.LANGUAGES, locales.names())

    def test_every_language_has_a_gettext_folder_and_both_ui_catalogs(self):
        catalogs = json.load(open(CATALOGS, encoding='utf-8'))
        for row in locales.languages():
            if row['code'] == 'en':
                continue
            self.assertTrue(os.path.isfile(os.path.join(WEB, 'pgadmin', 'translations', row['gettext'], 'LC_MESSAGES', 'messages.po')), row['code'])
            self.assertIn(row['code'], catalogs['shell'], row['code'])
            self.assertIn(row['code'], catalogs['gettext'], row['code'])

    def test_every_key_label_and_refusal_is_translated_in_every_language(self):
        table = json.load(open(os.path.join(WEB, 'pgadmin', 'cdeadmin', 'ui_descriptors', 'keybindings.json'), encoding='utf-8'))
        strings = set()
        for binding in table['bindings']:
            strings.add(binding['label'])
            if binding['target'].get('unavailable'):
                strings.add(binding['target']['unavailable'])
        catalogs = json.load(open(CATALOGS, encoding='utf-8'))['gettext']
        for code, catalog in catalogs.items():
            missing = sorted(text for text in strings if not catalog.get(text))
            self.assertEqual(missing, [], code)

    def test_no_catalogue_or_folder_is_outside_the_list(self):
        catalogs = json.load(open(CATALOGS, encoding='utf-8'))
        known = set(locales.codes())
        for group in ('shell', 'gettext'):
            self.assertEqual(set(catalogs[group]) - known, set(), group)
        folders = {d for d in os.listdir(os.path.join(WEB, 'pgadmin', 'translations')) if os.path.isdir(os.path.join(WEB, 'pgadmin', 'translations', d))}
        self.assertEqual(folders - {r['gettext'] for r in locales.languages()}, set())

    def test_the_list_matches_the_ddn_language_pack(self):
        if not os.path.isfile(DDN_INDEX):
            self.skipTest('the vendored SBN language pack is not present')
        text = open(DDN_INDEX, encoding='utf-8').read()
        index = json.loads(text[text.index('{'):text.rindex('}') + 1]) if not text.lstrip().startswith('{') else json.loads(text)
        ddn = {row['locale'] for row in index['languages']}
        ours = {row['ddn'] for row in locales.languages() if row['ddn'] != 'en'}
        self.assertEqual(ours, ddn - {'en'})
        for row in locales.languages():
            self.assertEqual(row['ddn'], row['code'])


class Normalisation(unittest.TestCase):
    def test_the_script_copy_of_the_list_matches_the_json(self):
        """The page loads its files through requirejs, which cannot read .json, so languages.js carries the same table."""
        import re
        folder = os.path.join(ROOT, 'web/pgadmin/static/js/cdeadmin_ui/i18n')
        text = open(os.path.join(folder, 'languages.js'), encoding='utf-8').read()
        body = text[text.index('return ') + len('return '):text.rindex('});')].rstrip().rstrip(';')
        self.assertEqual(json.loads(body), json.loads(open(os.path.join(folder, 'languages.json'), encoding='utf-8').read()))

    def test_legacy_and_regional_spellings_map_to_the_code(self):
        cases = {'pt_BR': 'pt-BR', 'pt-br': 'pt-BR', 'pt': 'pt-BR', 'pt-PT': 'pt-BR', 'zh_Hans_CN': 'zh-Hans', 'zh_Hant_TW': 'zh-Hant', 'zh': 'zh-Hans',
                 'zh-CN': 'zh-Hans', 'zh-SG': 'zh-Hans', 'zh-TW': 'zh-Hant', 'zh-HK': 'zh-Hant', 'fr-CA': 'fr', 'de_DE': 'de', 'EN': 'en', 'ja': 'ja'}
        for written, code in cases.items():
            self.assertEqual(locales.normalize(written), code, written)

    def test_unknown_is_the_fallback(self):
        self.assertIsNone(locales.normalize('xx'))
        self.assertEqual(locales.normalize('xx', 'en'), 'en')
        self.assertEqual(locales.normalize(None, 'en'), 'en')
        self.assertEqual(locales.normalize('', 'en'), 'en')

    def test_gettext_name_is_the_babel_folder(self):
        self.assertEqual(locales.gettext_name('pt-BR'), 'pt_BR')
        self.assertEqual(locales.gettext_name('zh-Hant'), 'zh_Hant_TW')
        self.assertEqual(locales.gettext_name('zh_Hans_CN'), 'zh_Hans_CN')
        self.assertEqual(locales.gettext_name('fr'), 'fr')
        self.assertEqual(locales.gettext_name('nonsense'), 'en')


if __name__ == '__main__':
    unittest.main()
