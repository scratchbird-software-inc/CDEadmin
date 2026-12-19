/* eslint-disable */
// Generated from languages.json (the one list); do not edit by hand. tools/tests/test_languages.py checks that the two agree.
// A script module, because the page loads these files through requirejs, which cannot read a .json file.
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define([], factory);
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.__SCRATCHROBIN_LANGUAGES__ = factory();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  return {
    "format": "scratchrobin-languages-1",
    "note": "The one list of interface languages. Codes are BCP 47 (language, then script or region where it distinguishes). 'gettext' is the folder name under web/pgadmin/translations (Babel needs an underscore form); it is not an external code. 'review' records whether a person has reviewed the translation: nothing in this repository records a person's review of any of them, so every one is 'unreviewed' until a reviewer and date are recorded here. 'ddn' is the same language in the DDN language pack (web/pgadmin/static/vendor/ddn/current/modular/ddn-languages-index.json); tools/tests/test_languages.py checks the two lists agree.",
    "default": "en",
    "languages": [
      {
        "code": "en",
        "name": "English",
        "native": "English",
        "gettext": "en",
        "dir": "ltr",
        "review": "source",
        "ddn": "en"
      },
      {
        "code": "zh-Hans",
        "name": "Chinese (Simplified)",
        "native": "中文（简体）",
        "gettext": "zh_Hans_CN",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "zh-Hans",
        "aliases": [
          "zh",
          "zh-CN",
          "zh-SG",
          "zh-Hans-CN"
        ]
      },
      {
        "code": "zh-Hant",
        "name": "Chinese (Traditional)",
        "native": "中文（繁體）",
        "gettext": "zh_Hant_TW",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "zh-Hant",
        "aliases": [
          "zh-TW",
          "zh-HK",
          "zh-MO",
          "zh-Hant-TW"
        ]
      },
      {
        "code": "cs",
        "name": "Czech",
        "native": "Čeština",
        "gettext": "cs",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "cs"
      },
      {
        "code": "fr",
        "name": "French",
        "native": "Français",
        "gettext": "fr",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "fr"
      },
      {
        "code": "de",
        "name": "German",
        "native": "Deutsch",
        "gettext": "de",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "de"
      },
      {
        "code": "id",
        "name": "Indonesian",
        "native": "Bahasa Indonesia",
        "gettext": "id",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "id"
      },
      {
        "code": "it",
        "name": "Italian",
        "native": "Italiano",
        "gettext": "it",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "it"
      },
      {
        "code": "ja",
        "name": "Japanese",
        "native": "日本語",
        "gettext": "ja",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "ja"
      },
      {
        "code": "ko",
        "name": "Korean",
        "native": "한국어",
        "gettext": "ko",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "ko"
      },
      {
        "code": "pl",
        "name": "Polish",
        "native": "Polski",
        "gettext": "pl",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "pl"
      },
      {
        "code": "pt-BR",
        "name": "Portuguese (Brazilian)",
        "native": "Português (Brasil)",
        "gettext": "pt_BR",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "pt-BR",
        "aliases": [
          "pt",
          "pt-PT"
        ]
      },
      {
        "code": "ru",
        "name": "Russian",
        "native": "Русский",
        "gettext": "ru",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "ru"
      },
      {
        "code": "es",
        "name": "Spanish",
        "native": "Español",
        "gettext": "es",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "es"
      },
      {
        "code": "sv",
        "name": "Swedish",
        "native": "Svenska",
        "gettext": "sv",
        "dir": "ltr",
        "review": "unreviewed",
        "ddn": "sv"
      }
    ]
  };
});
