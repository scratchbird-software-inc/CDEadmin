//////////////////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////////////////

import translations from 'translations';
import uiCatalogs from '../../pgadmin/static/js/cdeadmin_ui/i18n/ui_catalogs.json';
import {normalizeLocale} from '../../pgadmin/static/js/cdeadmin_ui/i18n/locales';

const BUILTIN_UI_CATALOGS = uiCatalogs?.gettext || {};

let currentLocale = 'en';
let catalogRevision = 0;
const reverseLookup = new Map();

// Mirrors pgadmin/static/js/gettext.js: a translation that is also an English source string is not mapped back.
const sourceStrings = new Set();
Object.keys(BUILTIN_UI_CATALOGS).forEach((loc) => {
  const cat = BUILTIN_UI_CATALOGS[loc];
  if (cat && typeof cat === 'object') Object.keys(cat).forEach((msgid) => sourceStrings.add(msgid));
});
Object.keys(translations || {}).forEach((msgid) => sourceStrings.add(msgid));

Object.keys(BUILTIN_UI_CATALOGS).forEach((loc) => {
  const cat = BUILTIN_UI_CATALOGS[loc];
  if (!cat || typeof cat !== 'object') return;
  Object.keys(cat).forEach((msgid) => {
    const val = cat[msgid];
    if (typeof val === 'string' && val && val !== msgid && !sourceStrings.has(val)) {
      reverseLookup.set(val, msgid);
    }
  });
});

function resolveBuiltinCatalog(normalizedLocale) {
  if (!normalizedLocale) return null;
  const code = normalizeLocale(normalizedLocale, null);
  if (!code || code === 'en') return null;
  return BUILTIN_UI_CATALOGS[code] || null;
}

function lookupRawTranslation(text) {
  if (typeof text !== 'string' || !text) return text;
  if (translations[text]) return translations[text];
  if (text.includes('…')) {
    const asciiKey = text.replace(/…/g, '...');
    if (translations[asciiKey]) return translations[asciiKey];
  } else if (text.includes('...')) {
    const ellipsisKey = text.replace(/\.\.\./g, '…');
    if (translations[ellipsisKey]) return translations[ellipsisKey];
  }
  return text;
}

export default function gettext(text, ...replaceArgs) {
  let rawTranslation = lookupRawTranslation(text);
  if (typeof text === 'string' && typeof rawTranslation === 'string' && rawTranslation !== text) {
    reverseLookup.set(rawTranslation, text);
  }

  if (replaceArgs.length === 0) {
    return rawTranslation;
  }

  try {
    return rawTranslation.split('%s')
      .map(function(w, i) {
        if (i > 0) {
          if (i - 1 < replaceArgs.length) {
            return [replaceArgs[i - 1], w].join('');
          } else {
            return ['%s', w].join('');
          }
        } else {
          return w;
        }
      })
      .join('');
  } catch (e) {
    console.error(e);
    return rawTranslation;
  }
}

gettext.setCatalog = function(nextCatalog, localeCode) {
  const normalizedLocale = String(localeCode || 'en').trim() || 'en';
  Object.keys(translations).forEach((k) => {
    delete translations[k];
  });
  if (normalizedLocale !== 'en') {
    const builtin = resolveBuiltinCatalog(normalizedLocale);
    if (builtin) {
      Object.keys(builtin).forEach((msgid) => {
        const val = builtin[msgid];
        translations[msgid] = val;
        if (val !== msgid) {
          reverseLookup.set(val, msgid);
        }
      });
    }
    if (nextCatalog && typeof nextCatalog === 'object') {
      Object.keys(nextCatalog).forEach((msgid) => {
        const val = nextCatalog[msgid];
        if (typeof val === 'string' && val) {
          translations[msgid] = val;
          if (val !== msgid) {
            reverseLookup.set(val, msgid);
          }
        }
      });
    }
  }
  const changed = currentLocale !== normalizedLocale || Boolean(nextCatalog);
  currentLocale = normalizedLocale;
  catalogRevision += 1;
  if (typeof document !== 'undefined' && document.documentElement) {
    document.documentElement.lang = normalizedLocale;
  }
  if (changed && typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(
      new CustomEvent('scratchrobin:language-changed', {
        detail: {locale: currentLocale, revision: catalogRevision},
      })
    );
  }
  return catalogRevision;
};

gettext.getLocale = function() {
  return currentLocale;
};

gettext.getRevision = function() {
  return catalogRevision;
};

gettext.retranslate = function(value) {
  if (typeof value !== 'string' || !value) return value;
  const msgid = reverseLookup.get(value) || value;
  return gettext(msgid);
};
