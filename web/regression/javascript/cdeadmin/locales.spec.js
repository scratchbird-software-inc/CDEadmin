import {normalizeLocale, languages, ddnLanguage, applyDdnLanguage, DDN_LANGUAGE_KEY} from '../../../pgadmin/static/js/cdeadmin_ui/i18n/locales';

describe('interface language codes', () => {
  it('names every language by a BCP 47 code', () => {
    languages().forEach((row) => {
      expect(row.code).toMatch(/^[a-z]{2,3}(-[A-Z][a-z]{3})?(-[A-Z]{2})?$/);
      expect(row.ddn).toBe(row.code);
    });
  });

  it('reads older spellings and maps them to the one code', () => {
    const cases = {pt_BR: 'pt-BR', pt: 'pt-BR', zh_Hans_CN: 'zh-Hans', zh_Hant_TW: 'zh-Hant', zh: 'zh-Hans', 'zh-TW': 'zh-Hant', 'fr-CA': 'fr', EN: 'en'};
    Object.entries(cases).forEach(([written, code]) => expect(normalizeLocale(written)).toBe(code));
    expect(normalizeLocale('xx', null)).toBeNull();
    expect(normalizeLocale('', 'en')).toBe('en');
  });

  it('passes the interface language to the DDN tools', () => {
    const saved = {};
    const storage = {setItem: (k, v) => { saved[k] = v; }};
    expect(applyDdnLanguage('pt_BR', storage)).toBe('pt-BR');
    expect(saved[DDN_LANGUAGE_KEY]).toBe('pt-BR');
    expect(ddnLanguage('zh_Hant_TW')).toBe('zh-Hant');
  });
});
