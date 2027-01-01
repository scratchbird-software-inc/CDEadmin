/* ScratchBird Studio website. PostgreSQL Licence. Theme, language, menus, enlarged pictures and the picture search.
   Every page can be read without this script: it is then English and follows the colours of the computer. */
(() => {
  'use strict';
  const root = document.documentElement, all = (q, from = document) => [...from.querySelectorAll(q)];
  root.classList.add('js');
  const own = {theme: 'sbstudio.site.theme', language: 'sbstudio.site.language'};
  const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const write = (key, value) => { try { localStorage.setItem(key, value); } catch { /* the choice then lasts for this page */ } };

  // Theme. The page's first script has already set the colours; this keeps the list and the page together.
  const themeList = document.querySelector('[data-theme-list]');
  const system = () => window.sbstudioSystemTheme();
  themeList.value = read(own.theme) || (new URLSearchParams(location.search).get('theme') || window.sbstudioNotationTheme() ? root.dataset.theme : 'system');
  if (!themeList.value) themeList.value = 'system';
  themeList.addEventListener('change', () => { write(own.theme, themeList.value); root.dataset.theme = themeList.value === 'system' ? system() : themeList.value; });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (themeList.value === 'system') root.dataset.theme = system(); });

  // Language. English is in the page; every other language is one file of texts, fetched when it is chosen.
  const languageList = document.querySelector('[data-language-list]');
  const known = all('option', languageList).map(o => o.value), english = new Map(), loaded = {};
  const base = document.currentScript.src.replace(/[^/]*$/, '');
  const match = tag => {
    if (!tag) return undefined;
    const exact = known.find(k => k.toLowerCase() === tag.toLowerCase());
    if (exact) return exact;
    let want; try { want = new Intl.Locale(tag).maximize(); } catch { return undefined; }
    return known.find(k => { const has = new Intl.Locale(k).maximize(); return has.language === want.language && (has.language !== 'zh' || has.script === want.script); });
  };
  const show = (code, texts = {}) => {
    for (const element of all('[data-t]')) {
      if (!english.has(element)) english.set(element, element.innerHTML);
      element.innerHTML = texts[element.dataset.t] ?? english.get(element);
    }
    for (const name of ['alt', 'aria-label', 'placeholder', 'content']) for (const element of all(`[data-t-${name}]`)) {
      const kept = `en-${name}`;
      if (!element.hasAttribute(`data-${kept}`)) element.setAttribute(`data-${kept}`, element.getAttribute(name));
      element.setAttribute(name, texts[element.getAttribute(`data-t-${name}`)] ?? element.getAttribute(`data-${kept}`));
    }
    root.lang = code;
    languageList.value = code;
    for (const element of all('[data-only-translated]')) element.hidden = code === 'en';
    search();
  };
  let wanted;
  window.SBSTUDIO_LANGUAGE = (code, texts) => { loaded[code] = texts; if (code === wanted) show(code, texts); };
  const choose = code => {
    wanted = code;
    if (code === 'en') show('en');
    else if (loaded[code]) show(code, loaded[code]);
    else { const file = document.createElement('script'); file.src = `${base}languages/${code}.js`; file.onerror = () => { if (wanted === code) show('en'); }; document.head.append(file); }
  };
  languageList.addEventListener('change', () => { write(own.language, languageList.value); choose(languageList.value); });

  // Menus: one open at a time; Escape or a click elsewhere closes them.
  const menus = all('.menus details'), nav = document.querySelector('.menus'), button = document.querySelector('.menu-button');
  menus.forEach(m => m.addEventListener('toggle', () => { if (m.open) menus.forEach(o => { if (o !== m) o.open = false; }); }));
  document.addEventListener('click', event => { if (!event.target.closest('.menus')) menus.forEach(m => { m.open = false; }); });
  document.addEventListener('keydown', event => { if (event.key === 'Escape') menus.forEach(m => { if (m.open) { m.open = false; m.querySelector('summary').focus(); } }); });
  button.addEventListener('click', () => button.setAttribute('aria-expanded', String(nav.classList.toggle('open'))));

  // Pictures open larger.
  const box = document.querySelector('dialog');
  if (box) {
    all('.zoom').forEach(z => z.addEventListener('click', () => { const from = z.querySelector('img'), to = box.querySelector('img'); to.src = from.src; to.alt = from.alt; box.showModal(); }));
    box.addEventListener('click', event => { if (event.target === box) box.close(); });
  }

  // Search: the pictures whose words hold every word that was typed, in the language shown.
  const pictures = document.querySelector('[data-pictures]'), field = document.querySelector('.controls input');
  function search() {
    if (!pictures) return;
    const words = field.value.toLocaleLowerCase().split(/\s+/).filter(Boolean);
    let count = 0;
    for (const figure of all('figure', pictures)) { const text = figure.textContent.toLocaleLowerCase(); figure.hidden = !words.every(w => text.includes(w)); count += !figure.hidden; }
    for (const group of all('section', pictures)) group.hidden = !group.querySelector('figure:not([hidden])');
    document.querySelector('[data-none]').hidden = count > 0;
  }
  if (pictures) {
    field.value = new URLSearchParams(location.search).get('q') || '';
    field.addEventListener('input', search);
    field.form.addEventListener('submit', event => { event.preventDefault(); search(); });
  }
  choose(match(new URLSearchParams(location.search).get('lang')) || match(read(own.language)) || match(read('ddn.language.v1')) || (navigator.languages || []).map(match).find(Boolean) || 'en');
})();
