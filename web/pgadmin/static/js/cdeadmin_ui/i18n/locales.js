/* eslint-disable */
/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////
//
// The interface languages, from the one list (languages.json; the Python side is pgadmin/utils/locales.py).
// Every language is named by its BCP 47 code ('pt-BR', 'zh-Hans'). Older underscore spellings ('pt_BR', 'zh_Hans_CN') and plain
// regional codes ('zh_TW', 'pt') are read and mapped to the one code; nothing writes them.

(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['sources/cdeadmin_ui/i18n/languages'], factory);
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(require('./languages'));
  } else {
    root.__SCRATCHROBIN_LOCALES__ = factory(root.__SCRATCHROBIN_LANGUAGES__);
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function (table) {

const fold = (value) => String(value).trim().replace(/_/g, '-').toLowerCase();
const index = new Map();
table.languages.forEach((row) => {
  [row.code, row.gettext, ...(row.aliases || [])].forEach((spelling) => index.set(fold(spelling), row.code));
});

const DEFAULT_LOCALE = table.default || 'en';

function normalizeLocale(value, fallback) {
  const missing = fallback === undefined ? DEFAULT_LOCALE : fallback;
  if (typeof value !== 'string' || !value.trim()) return missing;
  const folded = fold(value);
  if (index.has(folded)) return index.get(folded);
  const parts = folded.split('-');
  if (parts[0] === 'zh') return ['hant', 'tw', 'hk', 'mo'].some((p) => parts.includes(p)) ? 'zh-Hant' : 'zh-Hans';
  return index.get(parts[0]) || missing;
}

const languages = () => table.languages.map((row) => ({...row}));
const directionOf = (code) => (table.languages.find((row) => row.code === normalizeLocale(code)) || {}).dir || 'ltr';

// The DDN language pack uses the same codes, so the interface language is also the DDN tools' language: DDN reads the reader's saved choice from this key.
const DDN_LANGUAGE_KEY = 'ddn.language.v1';
const ddnLanguage = (code) => (table.languages.find((row) => row.code === normalizeLocale(code)) || {}).ddn || DEFAULT_LOCALE;

function applyDdnLanguage(code, storage) {
  const target = storage || (typeof localStorage !== 'undefined' ? localStorage : null);
  if (!target) return ddnLanguage(code);
  try { target.setItem(DDN_LANGUAGE_KEY, ddnLanguage(code)); } catch (error) { /* storage unavailable: DDN keeps its own choice */ }
  return ddnLanguage(code);
}

return {DEFAULT_LOCALE, DDN_LANGUAGE_KEY, normalizeLocale, languages, directionOf, ddnLanguage, applyDdnLanguage};
});
