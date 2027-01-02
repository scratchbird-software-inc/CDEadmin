import { drawerFor } from '../../viewer/src/drawer.js';
import { sbnLogoDataURL, sbnLogoDarkDataURL } from './brand.js';
import { uiIcon } from '../../viewer/src/ui-icons.js';
import { normalizeLocation, listRecords } from '../../model/src/index.js';
import { applyUIPreferences, installUITheme, UI_PRESENTATION_NAMES, UI_THEME_NAMES, watchUIPreferences } from '../../viewer/src/ui-theme.js';
import { createStandardDialog, numberField, syncNumberField } from '../../viewer/src/dialogs.js';
import { choiceField } from '../../viewer/src/choice-field.js';
import { DRAFT_KEY, encodeDraftAsset, readDocumentDraft, restoreDraftAssets } from './document-draft.js';
import { decodeSources } from '../../language/src/index.js';
import { replaceKeepingCaret } from '../../viewer/src/text-area.js';
import { findUICommand, commandEnabled, UI_COMMANDS_CHANGED } from '../../viewer/src/ui-commands.js';
import { floatPanel } from '../../viewer/src/popout.js';
import { createMenuBar, openPopupMenu } from './menus.js';
import { displayedLocale, languageInfo, onLanguageIndex, diagnosticText, availableLocales, chooseLocale, currentLocale, directionOf, label as setLabel, onLocaleChange, relabel, setLocale, t, PSEUDO_LOCALES } from '../../viewer/src/i18n.js';
import { shellMessages } from './messages-en.js';
import './messages-diagnostics-en.js';
const BLANK_DOCUMENT = '';
const examples = {
    'ERD whiteboard': 'erd Sales : Sales design\n    Customer\n    Order\n    connect Customer to Order\n',
    'Mind map': 'mindmap Product\n    Research\n        Interviews\n        Prototypes\n    Delivery\n        Design\n        Build\n',
    'Concept map': 'view Knowledge as "concept.map@1"\n    element Concept as object\n    element Evidence as object\n    connect Concept to Evidence as assoc : supports\n',
    'Table': 'data Tasks\n    task:lt:60.owner:lt.status:ct\n    Design.Alex.Draft\n    Build.Sam.In-progress\nview Records as table.records@1\n    with\n        projection.options\n            records Tasks\n            columns 3\n            missing gap\n',
};
/** Catalogue keys for the starters' display names; the English names stay the identity of each example. */
const STARTER_KEYS = { 'ERD whiteboard': 'shell.starter.erd', 'Mind map': 'shell.starter.mindmap', 'Concept map': 'shell.starter.concept', 'Table': 'shell.starter.table' };
const starterName = (name) => t(STARTER_KEYS[name] ?? name);
export function mountShell(factories) {
    const doc = document;
    const host = doc.defaultView;
    installUITheme(doc.body);
    // Display aids: the tools follow the computer (light or dark, more contrast, forced colours, reduced motion)
    // unless the reader chooses otherwise in View > Display. A host page may pass a theme with ?theme=.
    const query = new URLSearchParams(doc.defaultView?.location.search);
    const requestedTheme = query.get('theme');
    const urlTheme = requestedTheme === 'system' || UI_THEME_NAMES.includes(requestedTheme) ? requestedTheme : undefined;
    const DISPLAY_KEY = 'sbn.display.v1';
    // Interface language (part C): a saved choice wins, then ?lang=, then the computer's languages, then English.
    // The page direction follows the language; the diagram itself stays left to right.
    const LANGUAGE_KEY = 'sbn.language.v1';
    // The page's lang and dir describe what is on screen: English until an external language has loaded.
    const syncDocument = () => { const shown = displayedLocale(); doc.documentElement.lang = shown; doc.documentElement.dir = directionOf(shown); };
    const applyLanguage = (locale) => { setLocale(locale); syncDocument(); };
    const wantedLocale = () => chooseLocale({ saved: (() => { try {
            return localStorage.getItem(LANGUAGE_KEY);
        }
        catch {
            return null;
        } })(), requested: query.get('lang'), preferred: doc.defaultView?.navigator.languages ?? [] });
    applyLanguage(wantedLocale());
    // The translations are an optional pack beside the tool. If its index arrives after startup, choose again once,
    // unless the reader has already picked a language.
    let languagePicked = false;
    onLanguageIndex(() => { if (languagePicked)
        return; const next = wantedLocale(); if (next !== currentLocale())
        applyLanguage(next); });
    // Each language is listed by its own name (from the pack's index, else Intl), then its name in the language now shown
    // in brackets, so a reader of any language can recognise the others. The language now shown has its own name alone.
    const languageName = (locale) => {
        if (locale === 'en-XA')
            return t('shell.language.pseudoAccented');
        if (locale === 'ar-XB')
            return t('shell.language.pseudoRtl');
        const intl = (of, shown) => { try {
            return new Intl.DisplayNames([shown], { type: 'language' }).of(of) ?? '';
        }
        catch {
            return '';
        } };
        const own = languageInfo(locale)?.name || intl(locale, locale) || locale, shown = displayedLocale();
        if (locale === shown || PSEUDO_LOCALES.includes(shown))
            return own;
        const other = intl(locale, shown);
        return other && other.toLowerCase() !== own.toLowerCase() ? `${own} (${other})` : own;
    };
    /** Empty a labelled element and forget its key, so a later language change does not bring the old text back. */
    const clearLabel = (element) => { element.textContent = ''; element.removeAttribute('data-sbn-i18n'); element.removeAttribute('data-sbn-i18n-params'); };
    const chooseLanguage = (locale) => { languagePicked = true; applyLanguage(locale); try {
        localStorage.setItem(LANGUAGE_KEY, locale);
    }
    catch { /* Preferences are optional. */ } };
    const display = (() => { try {
        return JSON.parse(localStorage.getItem(DISPLAY_KEY) ?? '{}') ?? {};
    }
    catch {
        return {};
    } })();
    // The earlier "High contrast" switch becomes the high-contrast profile, so a saved choice is kept.
    try {
        if (!display.presentation && JSON.parse(localStorage.getItem('sbn.view.v1') ?? '{}')?.contrast)
            display.presentation = host?.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'contrast-dark' : 'contrast-light';
    }
    catch { /* Preferences are optional. */ }
    // The website's look is the tools' look: a ?theme= from a site link wins, then the website's own saved choice
    // (sbn.interface.v1), then this tool's earlier choice. A choice made here is written back for the website.
    const SITE_PREFERENCE_KEY = 'sbn.interface.v1';
    const siteTheme = () => { try {
        const name = JSON.parse(localStorage.getItem(SITE_PREFERENCE_KEY) ?? 'null')?.name;
        return name === 'system' || UI_THEME_NAMES.includes(name) ? name : undefined;
    }
    catch {
        return undefined;
    } };
    const followSiteTheme = urlTheme ?? siteTheme();
    if (followSiteTheme)
        display.theme = followSiteTheme;
    const shareTheme = (name) => {
        if (!name)
            return;
        try {
            localStorage.setItem(SITE_PREFERENCE_KEY, JSON.stringify({ name, overrides: {} }));
        }
        catch { /* Preferences are optional. */ }
        try {
            const next = new URL(host.location.href);
            if (next.searchParams.has('theme')) {
                next.searchParams.set('theme', name);
                host.history.replaceState(null, '', next.href);
            }
        }
        catch { /* A page without history keeps its address. */ }
    };
    const displayPreferences = () => ({ ...display, theme: display.theme ?? urlTheme ?? 'system' });
    const saveDisplay = () => { try {
        localStorage.setItem(DISPLAY_KEY, JSON.stringify(display));
    }
    catch { /* Preferences are optional. */ } };
    let displayApplied;
    const applyDisplay = () => { try {
        displayApplied = applyUIPreferences(doc.body, displayPreferences());
    }
    catch {
        for (const key of Object.keys(display))
            delete display[key];
        displayApplied = applyUIPreferences(doc.body, displayPreferences());
    } return displayApplied; };
    applyDisplay();
    // Vision aids (part B): a reader in a high-contrast display (chosen, or followed from the computer) sees every
    // diagram in the matching high-contrast theme. The file is unchanged, and exports keep the file's own theme.
    const readerTheme = () => displayApplied.theme === 'contrast-dark' ? 'high-contrast-dark' : displayApplied.theme === 'contrast-light' ? 'high-contrast-light' : undefined;
    let displayChanged = () => undefined;
    watchUIPreferences(doc.body, displayPreferences, applied => { displayApplied = applied; displayChanged(); });
    const isDesigner = factories.mode === 'designer', isVerifier = factories.mode === 'verifier';
    // ?display=diagram in the viewer shows only the finished diagram: no menus, toolbars, panels or status line.
    // The diagram keeps keyboard focus and its screen-reader text.
    const diagramOnly = factories.mode === 'viewer' && query.get('display') === 'diagram';
    if (diagramOnly)
        doc.body.dataset.sbnDisplay = 'diagram';
    const titleKey = isDesigner ? 'shell.title.designer' : isVerifier ? 'shell.title.verifier' : 'shell.title.viewer';
    doc.title = t(titleKey);
    onLocaleChange(() => { doc.title = t(titleKey); });
    const style = doc.createElement('style');
    style.textContent = `
:root{font-family:Inter,system-ui,sans-serif;color:var(--sbn-ui-text);background:var(--sbn-ui-bg)}
*{box-sizing:border-box}body{margin:0;min-height:100vh;height:100dvh;display:flex;flex-direction:column;background:var(--sbn-ui-bg);color:var(--sbn-ui-text);font-size:var(--sbn-ui-font-size)}
button,select,input,textarea{font:inherit}button{display:inline-flex;align-items:center;justify-content:center;gap:7px;cursor:pointer;border:1px solid var(--sbn-ui-border);background:var(--sbn-ui-surface);border-radius:9px;padding:6px 10px;color:var(--sbn-ui-text);transition:background .15s,border-color .15s,box-shadow .15s}
button:hover{background:color-mix(in srgb,var(--sbn-ui-accent) 9%,var(--sbn-ui-surface));border-color:color-mix(in srgb,var(--sbn-ui-accent) 55%,var(--sbn-ui-border))}button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible{outline:var(--sbn-ui-focus-width,2px) solid var(--sbn-ui-accent);outline-offset:3px}
button>svg,.app-source-heading>svg{width:16px;height:16px;flex:none}select,input{color:var(--sbn-ui-text);background:var(--sbn-ui-input);border:1px solid var(--sbn-ui-border);border-radius:8px;padding:5px 8px;min-height:30px}select{max-width:100%;text-overflow:ellipsis}button:disabled{cursor:default;opacity:.55}
.app-bar{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:6px 14px;min-height:48px;background:color-mix(in srgb,var(--sbn-ui-surface) 88%,transparent);border-bottom:1px solid var(--sbn-ui-border);backdrop-filter:blur(16px);flex:none}
.app-brand{display:flex;align-items:center;gap:10px;min-width:0}.app-brand-mark{display:grid;place-items:center;width:32px;height:32px;flex:none;border:1px solid color-mix(in srgb,var(--sbn-ui-accent) 25%,var(--sbn-ui-border));border-radius:9px;background:color-mix(in srgb,var(--sbn-ui-accent) 7%,var(--sbn-ui-bg))}.app-brand-mark img{width:22px;height:22px;object-fit:contain}.app-brand-mark .app-logo-dark{display:none}[data-sbn-ui-theme=dark] .app-brand-mark .app-logo-light,[data-sbn-ui-theme=midnight] .app-brand-mark .app-logo-light{display:none}[data-sbn-ui-theme=dark] .app-brand-mark .app-logo-dark,[data-sbn-ui-theme=midnight] .app-brand-mark .app-logo-dark{display:block}
.app-brand-copy{display:flex;flex-direction:column;gap:1px;min-width:0}.app-bar strong{font-size:14px;letter-spacing:-.03em;font-weight:700;line-height:1.2;white-space:nowrap}.app-bar small{font-size:10px;color:var(--sbn-ui-muted);letter-spacing:.02em;white-space:nowrap}.app-interface{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-left:auto}.app-interface label{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--sbn-ui-muted)}.app-interface select{min-width:90px;min-height:30px;padding:4px 8px}.app-interface button{min-height:30px;padding:4px 9px;font-size:12px}
.app-site-links{display:flex;align-items:center;gap:2px;flex-wrap:wrap}.app-site-links a{display:inline-flex;align-items:center;gap:5px;padding:5px 8px;border-radius:7px;color:var(--sbn-ui-muted);text-decoration:none;font-size:12px}.app-site-links a:hover{background:color-mix(in srgb,var(--sbn-ui-accent) 10%,transparent);color:var(--sbn-ui-text)}.app-site-links a svg{width:14px;height:14px}.app-site-links a[aria-current=page]{color:var(--sbn-ui-accent);background:color-mix(in srgb,var(--sbn-ui-accent) 12%,transparent);font-weight:650}
.app-document-toggle{display:none}.app-tools{display:flex;gap:6px;align-items:center;flex-wrap:wrap;padding:5px 14px;border-bottom:1px solid var(--sbn-ui-border);background:color-mix(in srgb,var(--sbn-ui-surface) 65%,var(--sbn-ui-bg));flex:none}.app-tools button{min-height:30px;padding:5px 9px;font-size:12px;white-space:nowrap}.app-tools label{display:flex;align-items:center;gap:6px;min-width:0;max-width:100%;font-size:11px;color:var(--sbn-ui-muted)}.app-tools label[hidden],.app-tools button[hidden],.app-source-toolbar button[hidden]{display:none}.app-tools select{min-width:0;max-width:240px;font-size:12px;min-height:30px}.app-tools input:not([type=file]){max-width:120px}.app-tools .app-primary,.app-source-toolbar .app-primary{background:var(--sbn-ui-accent);color:var(--sbn-ui-accent-text);border-color:transparent;font-weight:650}.app-tools .app-primary:hover,.app-source-toolbar .app-primary:hover{filter:brightness(1.08)}.app-tools .app-spacer{flex:1 1 auto}
.app-menu-host{position:relative}.app-menu{position:absolute;top:calc(100% + 4px);left:0;z-index:60;min-width:230px;display:grid;gap:2px;padding:6px;background:var(--sbn-ui-surface);border:1px solid var(--sbn-ui-border);border-radius:10px;box-shadow:0 14px 40px color-mix(in srgb,var(--sbn-ui-shadow) 70%,transparent)}.app-menu[hidden]{display:none}.app-menu button{justify-content:flex-start;gap:9px;border:0;background:transparent;border-radius:7px;padding:7px 9px;font-size:12px;width:100%;text-align:left}.app-menu button:hover,.app-menu button:focus-visible{background:color-mix(in srgb,var(--sbn-ui-accent) 12%,var(--sbn-ui-surface));color:var(--sbn-ui-text)}.app-menu button kbd{margin-left:auto;font:11px ui-monospace,monospace;color:var(--sbn-ui-muted)}.app-menu hr{width:100%;border:0;border-top:1px solid var(--sbn-ui-border);margin:3px 0}.app-menu .app-menu-head{padding:4px 9px 2px;font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:var(--sbn-ui-muted)}
.app-main{display:grid;grid-template-columns:minmax(230px,24%) minmax(0,1fr);flex:1;min-height:360px;gap:10px;padding:10px 12px;isolation:isolate;position:relative}.app-source{display:flex;flex-direction:column;min-height:0;min-width:0;border:1px solid var(--sbn-ui-border);border-radius:12px;background:var(--sbn-ui-surface);overflow:hidden;box-shadow:0 6px 24px color-mix(in srgb,var(--sbn-ui-shadow) 45%,transparent)}.app-source-heading{display:flex;align-items:center;gap:8px;padding:8px 10px;border-bottom:1px solid var(--sbn-ui-border);font-size:12px;font-weight:650}.app-source-heading>svg{color:var(--sbn-ui-accent)}.app-source-kind{margin-left:auto;font-size:10px;font-weight:500;color:var(--sbn-ui-muted);text-transform:uppercase;letter-spacing:.07em}
.app-source-toolbar{display:flex;align-items:center;gap:5px;flex-wrap:wrap;padding:6px 8px;border-bottom:1px solid var(--sbn-ui-border);background:color-mix(in srgb,var(--sbn-ui-surface) 65%,var(--sbn-ui-bg))}.app-source-toolbar button{min-height:28px;padding:3px 9px;font-size:12px}.app-source-toolbar .app-dirty{margin-left:auto;font-size:11px;color:var(--sbn-ui-muted)}.app-source-toolbar .app-dirty[data-state=dirty]{color:var(--sbn-ui-accent);font-weight:600}
.app-source textarea{width:100%;resize:none;flex:1;min-height:140px;border:0;outline-offset:-3px;padding:12px 14px;background:var(--sbn-ui-input);color:var(--sbn-ui-text);font:12px/1.6 'JetBrains Mono',ui-monospace,monospace;tab-size:4;border-radius:0;scrollbar-color:var(--sbn-ui-border) transparent;white-space:pre;overflow:auto}.app-source textarea[aria-invalid=true]{box-shadow:inset 3px 0 0 var(--sbn-ui-danger)}
.app-diagnostics{max-height:112px;overflow:auto;border-top:1px solid var(--sbn-ui-border);font-size:11px;line-height:1.45;background:color-mix(in srgb,var(--sbn-ui-danger) 7%,var(--sbn-ui-surface))}.app-diagnostics:empty{display:none}.app-diagnostics button{display:flex;gap:8px;width:100%;text-align:left;border:0;border-radius:0;background:transparent;padding:6px 10px;color:var(--sbn-ui-text);font-size:11px;line-height:1.45;justify-content:flex-start}.app-diagnostics button:hover{background:color-mix(in srgb,var(--sbn-ui-danger) 14%,var(--sbn-ui-surface))}.app-diagnostics b{flex:none;color:var(--sbn-ui-danger);font-weight:650}
.app-note{padding:7px 12px;font-size:11px;line-height:1.5;color:var(--sbn-ui-muted);border-top:1px solid var(--sbn-ui-border)}.app-note kbd{font:10px ui-monospace,monospace;padding:1px 4px;border:1px solid var(--sbn-ui-border);border-radius:4px}
.app-surface{min-width:0;min-height:0;background:var(--sbn-ui-surface);border:1px solid var(--sbn-ui-border);border-radius:12px;overflow:hidden;box-shadow:0 6px 24px color-mix(in srgb,var(--sbn-ui-shadow) 45%,transparent)}.app-surface>.sbn-viewer{height:100%;min-height:0;border:0}.app-main[data-source-hidden=true]{grid-template-columns:minmax(0,1fr)}.app-main[data-source-hidden=true]>.app-source{display:none}
.app-banner{grid-column:1/-1;display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:8px 12px;border:1px solid color-mix(in srgb,var(--sbn-ui-accent) 40%,var(--sbn-ui-border));border-radius:10px;background:color-mix(in srgb,var(--sbn-ui-accent) 9%,var(--sbn-ui-surface));font-size:12px}.app-banner button{min-height:28px;padding:3px 9px;font-size:12px}.app-banner .app-primary{background:var(--sbn-ui-accent);color:var(--sbn-ui-accent-text);border-color:transparent;font-weight:650}.app-banner .app-spacer{flex:1 1 auto}
.app-status{padding:6px 14px;font-size:11px;line-height:1.5;color:var(--sbn-ui-muted);border-top:1px solid var(--sbn-ui-border);background:var(--sbn-ui-surface);flex:none;display:flex;gap:16px;align-items:center}.app-status:empty{display:none}.app-status .app-status-text{flex:1 1 auto;min-width:0}.app-status .app-saved{flex:none;color:var(--sbn-ui-muted)}.app-error .app-status-text{color:var(--sbn-ui-danger)}.app-report{padding:24px;overflow:auto;height:100%}.app-report h2{font-size:20px;letter-spacing:-.03em;margin:0 0 10px}.app-report>p{color:var(--sbn-ui-muted);font-size:12px}.app-report>input{width:min(100%,420px);margin:8px 0 18px}.app-report table{width:100%;border-collapse:collapse;text-align:left;font-size:12px}.app-report th,.app-report td{padding:12px 10px;border-bottom:1px solid var(--sbn-ui-border);vertical-align:top;overflow-wrap:anywhere}.app-report th{background:var(--sbn-ui-bg)}.app-report code{white-space:pre-wrap}.app-pending{font-weight:600;color:var(--sbn-ui-accent)}
.app-toasts{position:fixed;right:16px;bottom:48px;z-index:80;display:grid;gap:6px;pointer-events:none}.app-toast{pointer-events:auto;display:flex;align-items:center;gap:8px;padding:8px 12px;border-radius:10px;background:var(--sbn-ui-text);color:var(--sbn-ui-bg);font-size:12px;box-shadow:0 10px 30px color-mix(in srgb,var(--sbn-ui-shadow) 60%,transparent);animation:app-toast-in .18s ease-out}.app-toast[data-kind=error]{background:var(--sbn-ui-danger);color:#fff}.app-toast svg{width:14px;height:14px;flex:none}@keyframes app-toast-in{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.app-samples{display:grid;gap:4px;max-height:360px;overflow:auto;border:1px solid var(--sbn-ui-border);border-radius:8px;padding:4px}.app-samples button{justify-content:flex-start;text-align:left;border:0;background:transparent;border-radius:6px;padding:6px 8px;gap:8px;width:100%}.app-samples button[aria-pressed=true]{background:color-mix(in srgb,var(--sbn-ui-accent) 15%,var(--sbn-ui-surface));color:var(--sbn-ui-accent)}.app-samples small{color:var(--sbn-ui-muted);margin-left:auto;font-size:10px;white-space:nowrap}.app-samples .app-menu-head{padding:6px 8px 2px;font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:var(--sbn-ui-muted)}
.app-shortcuts{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;font-size:12px;margin:0}.app-shortcuts dt{font:11px ui-monospace,monospace;color:var(--sbn-ui-accent);white-space:nowrap}.app-shortcuts dd{margin:0}
@media(max-width:1050px){.app-bar{gap:10px;padding:6px 12px}.app-tools{padding:5px 12px}.app-main{padding:8px;gap:8px;grid-template-columns:minmax(210px,25%) minmax(0,1fr)}.app-tools select{max-width:200px}.app-bar small{display:none}}
@media(max-width:750px){.app-document-toggle{display:inline-flex}.app-status{flex-wrap:wrap;gap:4px 16px}.app-status .app-saved{flex:0 1 auto;min-width:0}.app-status .app-status-text{overflow-wrap:anywhere}.app-tools:not([data-expanded=true]){display:none}body{height:auto;min-height:100dvh}.app-bar{padding:8px 10px;gap:8px}.app-brand{flex:1 1 auto}.app-interface{margin-left:0;gap:6px}.app-bar strong{font-size:13px}.app-interface label{font-size:11px}.app-tools{padding:8px 10px;gap:6px}.app-tools label{flex-wrap:wrap}.app-tools select{max-width:calc(100vw - 70px)}.app-main{grid-template-columns:minmax(0,1fr);flex:none;min-height:0;padding:8px;gap:8px}.app-source{height:280px}.app-surface{height:660px}.app-main[data-source-hidden=true] .app-surface{height:max(500px,calc(100dvh - 170px))}.app-status{padding:6px 10px}.app-report{padding:16px}.app-report td{padding:8px 5px}.app-toasts{right:8px;left:8px;bottom:40px}}
@media(max-width:760px){.app-surface:has(.sbn-viewer[data-sbn-dock-left]),.app-surface:has(.sbn-viewer[data-sbn-dock-right]){height:max(880px,calc(100dvh - 170px))}.app-surface:has(.sbn-viewer[data-sbn-dock-left][data-sbn-dock-right]){height:max(1100px,calc(100dvh - 170px))}}
@media(prefers-reduced-motion:reduce){button{transition:none}.app-toast{animation:none}}
.app-menubar{display:flex;align-items:center;gap:1px;min-width:0;flex:0 1 auto}.app-menubar>.app-menu-host>button{border:0;background:transparent;border-radius:7px;padding:5px 9px;min-height:30px;font-size:12.5px;font-weight:550;color:var(--sbn-ui-text)}.app-menubar>.app-menu-host>button:hover,.app-menubar>.app-menu-host>button[aria-expanded=true]{background:color-mix(in srgb,var(--sbn-ui-accent) 13%,transparent)}
.app-menu{max-height:calc(100dvh - 90px);overflow:auto;min-width:260px}.app-menu button{gap:6px}.app-menu button[aria-disabled=true]{opacity:.5;cursor:default}.app-menu button[aria-disabled=true]:hover{background:transparent}.app-menu .app-menu-check{width:14px;flex:none;text-align:center;color:var(--sbn-ui-accent);font-weight:700}.app-menu .app-menu-label{flex:1 1 auto;white-space:nowrap}.app-menu .app-menu-arrow{margin-left:auto;color:var(--sbn-ui-muted)}.app-menu .app-menu-badge{font-size:9.5px;letter-spacing:.04em;padding:1px 6px;border-radius:999px;border:1px solid var(--sbn-ui-border);color:var(--sbn-ui-muted);white-space:nowrap}.app-menu .app-menu-head{padding-left:29px}
.app-submenu-host{position:relative}.app-submenu{position:absolute;top:-6px;left:calc(100% + 2px);z-index:61}.app-submenu[data-flip]{left:auto;right:calc(100% + 2px)}
.app-bar .app-site-links:not(.app-mode-links) a span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}.app-bar .app-site-links:not(.app-mode-links) a{padding:5px 6px}
.app-main{grid-template-columns:var(--sbn-source-width,340px) 6px minmax(0,1fr);gap:0 4px}.app-main>.app-source{grid-column:1}.app-main>.app-splitter{grid-column:2}.app-main>.app-surface{grid-column:3}.app-main>.app-rail{display:none}
.app-splitter{cursor:col-resize;border-radius:4px;align-self:stretch;position:relative;outline-offset:-2px;touch-action:none}.app-splitter::after{content:'';position:absolute;inset:30% 2px;border-radius:2px;background:var(--sbn-ui-border);opacity:0;transition:opacity .15s}.app-splitter:hover::after,.app-splitter:focus-visible::after,.app-splitter[data-dragging]::after{opacity:1}
.app-rail{display:flex;flex-direction:column;align-items:center;gap:6px;padding:6px 0;border:1px solid var(--sbn-ui-border);border-radius:10px;background:var(--sbn-ui-surface)}.app-rail button{writing-mode:vertical-rl;transform:rotate(180deg);padding:10px 4px;min-height:0;font-size:11.5px;border:0;background:transparent;gap:6px}.app-rail button svg{transform:rotate(90deg)}
.app-source-heading .sbn-drawer-controls{display:flex;gap:2px;margin-left:auto}.app-source-heading .sbn-drawer-controls button{padding:4px;min-width:24px;width:24px;border:0;background:transparent;color:var(--sbn-ui-muted)}.app-source-heading .sbn-drawer-controls button[hidden]{display:none}.app-source-heading .app-source-collapse{margin-left:2px}
.app-main[data-source-hidden=true],.app-main[data-source-detached=true]{grid-template-columns:30px minmax(0,1fr)}.app-main[data-source-hidden=true]>.app-rail,.app-main[data-source-detached=true]>.app-rail{display:flex;grid-column:1}.app-main[data-source-hidden=true]>.app-surface,.app-main[data-source-detached=true]>.app-surface{grid-column:2}.app-main[data-source-hidden=true]>.app-splitter,.app-main[data-source-detached=true]>.app-splitter{display:none}.app-main[data-source-detached=true]>.app-source{display:none}
.app-source-heading .app-source-collapse{margin-left:4px;min-height:24px;padding:2px 6px;font-size:11px;border-color:transparent;background:transparent}.app-source-heading .app-source-collapse svg{width:13px;height:13px}
.app-zoom{display:flex;align-items:center;gap:2px;flex:none}.app-zoom[hidden]{display:none}.app-zoom button{min-height:22px;padding:1px 7px;font-size:11px;border-color:transparent;background:transparent}.app-zoom .app-zoom-value{min-width:62px;font-variant-numeric:tabular-nums;border-color:var(--sbn-ui-border)}
.app-bar{position:relative}.app-bar:has(.app-menubar[data-open]){z-index:55}.app-surface[data-sbn-menus] .sbn-viewer>.sbn-viewer-toolbar:not(.sbn-designer-toolbar),.app-surface[data-sbn-quick=hidden] .sbn-designer-toolbar{height:0;min-height:0;padding:0;margin:0;border:0;overflow:hidden;visibility:hidden}
/* With menus, the viewer toolbar row comes back only for SBNA playback, showing just that group. */
.app-surface[data-sbn-menus] .sbn-viewer>.sbn-viewer-toolbar:not(.sbn-designer-toolbar):has(>.sbn-toolbar-group[data-sbn-i18n-aria-label="viewer.group.animation"]:not([hidden])){height:auto;min-height:0;padding:6px 10px;border-bottom:1px solid var(--sbn-ui-border);overflow:visible;visibility:visible}.app-surface[data-sbn-menus] .sbn-viewer>.sbn-viewer-toolbar:not(.sbn-designer-toolbar)>:not(.sbn-toolbar-group[data-sbn-i18n-aria-label="viewer.group.animation"]){display:none}
.app-surface[data-sbn-outline=hidden] .sbn-viewer-outline{display:none}.app-surface[data-sbn-outline=hidden] .sbn-viewer:not([data-sbn-dock-left]){grid-template-columns:minmax(0,1fr)}.app-surface[data-sbn-outline=hidden] .sbn-viewer:not([data-sbn-dock-left]) .sbn-viewer-stage{grid-column:1}.app-surface[data-sbn-outline=hidden] .sbn-viewer:not([data-sbn-dock-left])[data-sbn-dock-right]{grid-template-columns:minmax(0,1fr) 320px}.app-surface[data-sbn-outline=hidden] .sbn-viewer:not([data-sbn-dock-left])[data-sbn-dock-right] .sbn-designer-dock-right{grid-column:2}
body[data-sbn-status=hidden] .app-status{display:none}
body[data-sbn-display=diagram] :is(.app-source,.app-tools,.app-bar,.app-status,.app-toasts,.app-site-slot){display:none!important}body[data-sbn-display=diagram] .app-main{display:block;flex:none;height:100dvh;min-height:200px;padding:0}body[data-sbn-display=diagram] .app-surface{height:100%;border:0;border-radius:0;box-shadow:none}
body[data-sbn-motion=reduced] *,body[data-sbn-motion=reduced] *::before,body[data-sbn-motion=reduced] *::after{transition:none!important;animation:none!important;scroll-behavior:auto!important}
body[data-sbn-ui-presentation]:not([data-sbn-ui-presentation=standard]){line-height:var(--sbn-ui-line-height)}body:is([data-sbn-ui-theme=contrast-light],[data-sbn-ui-theme=contrast-dark]) :is(button,select,input,textarea){border-width:2px}
@media(forced-colors:active){button,select,input,textarea{border:1px solid ButtonText}:focus-visible{outline-color:Highlight!important}}
.app-command-list{display:grid;gap:2px;max-height:360px;overflow:auto;margin-top:8px}.app-command-list button{justify-content:flex-start;text-align:left;border:0;background:transparent;padding:6px 8px;gap:8px;width:100%}.app-command-list button[aria-selected=true]{background:color-mix(in srgb,var(--sbn-ui-accent) 15%,var(--sbn-ui-surface))}.app-command-list small{color:var(--sbn-ui-muted)}.app-command-list kbd{margin-left:auto;font:11px ui-monospace,monospace;color:var(--sbn-ui-muted)}
.app-tools[data-empty=true]{display:none}
@media(max-width:1050px){.app-bar .app-mode-links a span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}}
@media(max-width:750px){.app-menubar{order:3;flex:1 1 100%;flex-wrap:wrap}.app-menubar>.app-menu-host>button{padding:4px 7px}.app-main,.app-main[data-source-hidden=true],.app-main[data-source-detached=true]{grid-template-columns:minmax(0,1fr)}.app-main>.app-source,.app-main>.app-surface,.app-main>.app-rail{grid-column:1!important}.app-main>.app-splitter{display:none}.app-rail{flex-direction:row;padding:0 6px}.app-rail button{writing-mode:horizontal-tb;transform:none}.app-rail button svg{transform:none}.app-tools[data-empty=true]{display:none!important}}`;
    doc.head.append(style);
    const bar = doc.createElement('header');
    bar.className = 'app-bar';
    const brandGroup = doc.createElement('div');
    brandGroup.className = 'app-brand';
    const mark = doc.createElement('span');
    mark.className = 'app-brand-mark';
    for (const [className, src] of [['app-logo-light', sbnLogoDataURL], ['app-logo-dark', sbnLogoDarkDataURL]]) {
        const logo = doc.createElement('img');
        logo.className = className;
        logo.src = src;
        logo.alt = 'SBN';
        logo.width = 22;
        logo.height = 22;
        mark.append(logo);
    }
    const brandCopy = doc.createElement('div');
    brandCopy.className = 'app-brand-copy';
    const brand = doc.createElement('strong');
    setLabel(brand, titleKey);
    const sub = doc.createElement('small');
    const brandParams = { edition: factories.edition === 'complete' ? '@shell.edition.complete' : '@shell.edition.native' };
    setLabel(sub, 'shell.brand.subtitle', 'text', brandParams);
    setLabel(brandGroup, 'shell.brand.subtitle', 'title', brandParams);
    brandCopy.append(brand, sub);
    brandGroup.append(mark, brandCopy);
    bar.append(brandGroup);
    // The website navigation (if any) mounts its links into this slot so the tool needs one bar, not two.
    const siteSlot = doc.createElement('div');
    siteSlot.className = 'app-site-slot';
    bar.append(siteSlot);
    const interfaceControls = doc.createElement('div');
    interfaceControls.className = 'app-interface';
    bar.append(interfaceControls);
    const tools = doc.createElement('nav');
    tools.className = 'app-tools';
    setLabel(tools, 'shell.tools.label', 'aria-label');
    const main = doc.createElement('main');
    main.className = 'app-main';
    const panel = doc.createElement('section');
    panel.className = 'app-source';
    setLabel(panel, 'shell.source.label', 'aria-label');
    const sourceLabel = doc.createElement('label');
    setLabel(sourceLabel, 'shell.source.label');
    const sourceHeading = doc.createElement('div');
    sourceHeading.className = 'app-source-heading';
    const sourceKind = doc.createElement('small');
    sourceKind.className = 'app-source-kind';
    setLabel(sourceKind, factories.mode === 'viewer' ? 'shell.source.readOnly' : 'shell.source.kind');
    sourceHeading.append(uiIcon(doc, 'code'), sourceLabel, sourceKind);
    const sourceToolbar = doc.createElement('div');
    sourceToolbar.className = 'app-source-toolbar';
    sourceToolbar.setAttribute('role', 'toolbar');
    setLabel(sourceToolbar, 'shell.source.actions', 'aria-label');
    const editor = doc.createElement('textarea');
    editor.dir = 'ltr'; // SBN source is code: it stays left to right in a right-to-left interface.
    editor.id = 'sbn-source';
    setLabel(editor, 'shell.source.label', 'aria-label');
    editor.spellcheck = false;
    editor.readOnly = factories.mode === 'viewer';
    editor.wrap = 'off';
    sourceLabel.htmlFor = editor.id;
    const diagnosticsList = doc.createElement('div');
    diagnosticsList.className = 'app-diagnostics';
    diagnosticsList.setAttribute('role', 'list');
    setLabel(diagnosticsList, 'shell.source.problems', 'aria-label');
    const sourceNote = doc.createElement('div');
    sourceNote.className = 'app-note';
    // One translatable sentence; the key names inside it are <kbd> elements, so the note is rebuilt on a language change.
    const renderSourceNote = () => {
        sourceNote.replaceChildren();
        for (const [index, part] of t(isDesigner ? 'shell.source.note.designer' : 'shell.source.note.reader').split(/\{(apply|escape|tab)\}/).entries()) {
            if (index % 2 === 0) {
                if (part)
                    sourceNote.append(doc.createTextNode(part));
                continue;
            }
            const kbd = doc.createElement('kbd');
            kbd.textContent = part === 'apply' ? 'Ctrl+Enter' : part === 'escape' ? 'Esc' : 'Tab';
            sourceNote.append(kbd);
        }
    };
    renderSourceNote();
    onLocaleChange(renderSourceNote);
    panel.append(sourceHeading, sourceToolbar, editor, diagnosticsList, sourceNote);
    const surface = doc.createElement('section');
    surface.className = 'app-surface';
    setLabel(surface, isVerifier ? 'shell.surface.results' : 'shell.surface.workspace', 'aria-label');
    main.append(panel, surface);
    const status = doc.createElement('footer');
    status.className = 'app-status';
    const statusText = doc.createElement('span');
    statusText.className = 'app-status-text';
    statusText.setAttribute('role', 'status');
    statusText.setAttribute('aria-live', 'polite');
    const savedIndicator = doc.createElement('span');
    savedIndicator.className = 'app-saved';
    status.append(statusText, savedIndicator);
    const toasts = doc.createElement('div');
    toasts.className = 'app-toasts';
    toasts.setAttribute('aria-live', 'polite');
    doc.body.replaceChildren(bar, tools, main, status, toasts);
    const files = new Map(), assets = new Map();
    let liveApplying = false; // a live source apply is in progress
    let entry = 'main.sbnd', sequence = 0, lastReport, viewer, designer, editorDirty = false, sourceConflict = false, editGeneration = 0, openGeneration = 0, pendingDocument = false;
    let cleanState = '', dirty = false, documentEntry = entry, replacing = false;
    let draftAssets = [], recoveryBanner;
    /** What File › Revert returns to: the sources and assets as last opened. */
    let lastOpened;
    let requestedView = factories.initial?.view;
    let pendingRecovery = isDesigner && !factories.initial ? readDocumentDraft(localStorageValue(DRAFT_KEY)) : undefined;
    function localStorageValue(key) { try {
        return localStorage.getItem(key);
    }
    catch {
        return null;
    } }
    function workingSources() { return { entry: documentEntry, files: [...files.values()].map(file => file.id === entry && file.text !== editor.value ? { ...file, text: editor.value, originalBytes: new TextEncoder().encode(editor.value) } : file) }; }
    function contentState() { const source = workingSources(); return JSON.stringify([source.entry, source.files.map(file => [file.id, file.text]).sort((a, b) => String(a[0]).localeCompare(String(b[0])))]); }
    function markClean() { cleanState = contentState(); setDirty(false); }
    function clearRecovery() { pendingRecovery = undefined; recoveryBanner?.remove(); recoveryBanner = undefined; clearTimeout(draftTimer); try {
        localStorage.removeItem(DRAFT_KEY);
    }
    catch { } clearLabel(savedIndicator); }
    const setDirty = (value) => { dirty = isDesigner && value; doc.documentElement.dataset.sbnDirty = String(value); dirtyLabel.dataset.state = value ? 'dirty' : 'clean'; if (value)
        setLabel(dirtyLabel, 'shell.dirty.unsaved');
    else
        clearLabel(dirtyLabel); };
    let cancellation;
    const verifier = isVerifier ? factories.verifier(factories.options()) : undefined;
    const toast = (text, kind = 'info') => {
        const item = doc.createElement('div');
        item.className = 'app-toast';
        item.dataset.kind = kind;
        item.append(uiIcon(doc, kind === 'error' ? 'info' : 'check'), doc.createTextNode(text));
        toasts.append(item);
        while (toasts.children.length > 4)
            toasts.firstElementChild?.remove();
        setTimeout(() => { item.remove(); }, kind === 'error' ? 7000 : 3800);
    };
    const showError = (error) => { status.classList.add('app-error'); statusText.textContent = error instanceof Error ? error.message : String(error); toast(statusText.textContent, 'error'); };
    // A status message can name its catalogue key, so it is re-rendered when the language changes.
    let statusKey;
    const notify = (text, key) => { status.classList.remove('app-error'); statusText.textContent = text; statusKey = key; };
    const iconFor = { 'Open files…': 'folder', 'Open a sample…': 'layers', 'New diagram…': 'plus', 'Verify': 'check', 'Open': 'eye', 'Apply source': 'pen', 'Reload source': 'code', 'Download report': 'download', 'Download .sbnd': 'download', 'Export SVG': 'download', 'Export PNG': 'download', 'Export JSON': 'download', 'Export Markdown': 'download', 'Export CSV': 'download', 'Download assets': 'download', 'Keyboard shortcuts': 'info' };
    // `key` is the catalogue key; its English text names the icon and the primary style, and the caption sits in its own
    // span so a language change re-labels it without removing the icon.
    const makeButton = (key, action, host = tools) => {
        const text = shellMessages[key];
        const result = doc.createElement('button');
        result.type = 'button';
        const caption = doc.createElement('span');
        setLabel(caption, key);
        result.append(caption);
        if (iconFor[text])
            result.prepend(uiIcon(doc, iconFor[text]));
        if (['Verify', 'Open', 'Apply source'].includes(text))
            result.classList.add('app-primary');
        result.addEventListener('click', () => { Promise.resolve().then(action).catch(showError); });
        host.append(result);
        return result;
    };
    const labelled = (key, control, host = tools) => { const tag = doc.createElement('label'), caption = doc.createElement('span'); setLabel(caption, key); tag.append(caption, control); host.append(tag); return tag; };
    // ----- Source drawer: docked at the left, collapses to a rail, resizes, floats or pops out -----
    panel.id = 'sbn-source-panel';
    const collapseSource = doc.createElement('button');
    collapseSource.type = 'button';
    collapseSource.className = 'app-source-collapse';
    setLabel(collapseSource, 'shell.source.hide', 'aria-label');
    setLabel(collapseSource, 'shell.source.hide.title', 'title', { shortcut: 'Ctrl+\\' });
    collapseSource.append(uiIcon(doc, 'arrow-left'));
    collapseSource.setAttribute('aria-expanded', 'true');
    collapseSource.setAttribute('aria-controls', panel.id);
    sourceHeading.append(collapseSource);
    const rail = doc.createElement('div');
    rail.className = 'app-rail';
    const expandSource = doc.createElement('button');
    expandSource.type = 'button';
    expandSource.append(uiIcon(doc, 'code'), setLabel(doc.createElement('span'), 'shell.source.kind'));
    setLabel(expandSource, 'shell.source.show', 'aria-label');
    setLabel(expandSource, 'shell.source.show.title', 'title', { shortcut: 'Ctrl+\\' });
    expandSource.setAttribute('aria-expanded', 'false');
    expandSource.setAttribute('aria-controls', panel.id);
    rail.append(expandSource);
    const splitter = doc.createElement('div');
    splitter.className = 'app-splitter';
    splitter.tabIndex = 0;
    splitter.setAttribute('role', 'separator');
    splitter.setAttribute('aria-orientation', 'vertical');
    setLabel(splitter, 'shell.splitter.label', 'aria-label');
    splitter.setAttribute('aria-controls', panel.id);
    setLabel(splitter, 'shell.splitter.title', 'title');
    main.prepend(rail);
    panel.after(splitter);
    const VIEW_KEY = 'sbn.view.v1';
    const viewPrefs = (() => { try {
        return JSON.parse(localStorage.getItem(VIEW_KEY) ?? '{}') ?? {};
    }
    catch {
        return {};
    } })();
    const saveViewPrefs = () => { try {
        localStorage.setItem(VIEW_KEY, JSON.stringify(viewPrefs));
    }
    catch { /* Preferences are optional. */ } };
    const setSourceWidth = (width, persist = true) => {
        const limit = Math.max(260, Math.min(900, (doc.defaultView?.innerWidth ?? 1200) * .6));
        const value = Math.round(Math.max(220, Math.min(limit, width)));
        main.style.setProperty('--sbn-source-width', value + 'px');
        splitter.setAttribute('aria-valuenow', String(value));
        splitter.setAttribute('aria-valuemin', '220');
        splitter.setAttribute('aria-valuemax', String(Math.round(limit)));
        if (persist) {
            viewPrefs.sourceWidth = value;
            saveViewPrefs();
        }
    };
    setSourceWidth(viewPrefs.sourceWidth ?? 340, false);
    let splitDrag;
    splitter.addEventListener('pointerdown', event => { if (event.button !== 0)
        return; splitDrag = { id: event.pointerId, x: event.clientX, width: panel.getBoundingClientRect().width }; splitter.setPointerCapture(event.pointerId); splitter.dataset.dragging = ''; event.preventDefault(); });
    splitter.addEventListener('pointermove', event => { if (splitDrag?.id === event.pointerId)
        setSourceWidth(splitDrag.width + event.clientX - splitDrag.x, false); });
    const endSplit = () => { if (!splitDrag)
        return; splitDrag = undefined; delete splitter.dataset.dragging; setSourceWidth(panel.getBoundingClientRect().width); };
    splitter.addEventListener('pointerup', endSplit);
    splitter.addEventListener('pointercancel', endSplit);
    splitter.addEventListener('keydown', event => {
        const step = event.shiftKey ? 64 : 16, current = panel.getBoundingClientRect().width;
        if (event.key === 'ArrowLeft') {
            event.preventDefault();
            setSourceWidth(current - step);
        }
        else if (event.key === 'ArrowRight') {
            event.preventDefault();
            setSourceWidth(current + step);
        }
        else if (event.key === 'Home') {
            event.preventDefault();
            setSourceWidth(220);
        }
        else if (event.key === 'End') {
            event.preventDefault();
            setSourceWidth(900);
        }
    });
    const showSource = (hidden, persist = false) => {
        if (detachedPanels.has('source')) {
            if (!hidden)
                detachedPanels.get('source').focus();
            return;
        }
        main.dataset.sourceHidden = String(hidden);
        collapseSource.setAttribute('aria-expanded', String(!hidden));
        expandSource.setAttribute('aria-expanded', String(!hidden));
        if (persist) {
            viewPrefs.sourceHidden = hidden;
            saveViewPrefs();
        }
        refreshMenus();
    };
    const detachedPanels = new Map();
    let refreshMenus = () => { };
    const narrow = !!doc.defaultView?.matchMedia('(max-width:750px)').matches;
    showSource(!isVerifier && (narrow || viewPrefs.sourceHidden === true));
    collapseSource.addEventListener('click', () => { if (detachedPanels.has('source')) {
        setPanelMode(panelOf('source'), 'hidden');
        return;
    } showSource(true, true); surface.querySelector('.sbn-viewer-stage>svg')?.focus({ preventScroll: true }); });
    expandSource.addEventListener('click', () => { showSource(false, true); editor.focus({ preventScroll: true }); });
    tools.id = 'sbn-document-tools';
    tools.dataset.expanded = 'false';
    const documentToggle = doc.createElement('button');
    documentToggle.className = 'app-document-toggle';
    documentToggle.type = 'button';
    documentToggle.append(uiIcon(doc, 'folder'), setLabel(doc.createElement('span'), 'shell.tools.toggle'));
    documentToggle.setAttribute('aria-controls', tools.id);
    documentToggle.setAttribute('aria-expanded', 'false');
    interfaceControls.append(documentToggle);
    documentToggle.addEventListener('click', () => { const expanded = tools.dataset.expanded !== 'true'; tools.dataset.expanded = String(expanded); documentToggle.setAttribute('aria-expanded', String(expanded)); });
    const fileSelect = doc.createElement('select');
    setLabel(fileSelect, 'shell.file.select', 'aria-label');
    setLabel(fileSelect, 'shell.file.select.title', 'title');
    function refreshFiles() {
        fileSelect.replaceChildren();
        for (const name of files.keys()) {
            const option = doc.createElement('option');
            option.value = name;
            option.textContent = name;
            fileSelect.append(option);
        }
        fileSelect.value = entry;
        fileSelect.parentElement.hidden = files.size < 2;
        refreshSourceState();
    }
    function refreshSourceState() {
        editor.readOnly = factories.mode === 'viewer' || files.get(entry)?.writable === false;
        setLabel(sourceKind, editor.readOnly ? 'shell.source.readOnly' : 'shell.source.kind');
        applyButton.disabled = isDesigner && editor.readOnly;
    }
    const input = doc.createElement('input');
    input.type = 'file';
    input.multiple = true;
    input.hidden = true;
    input.accept = '.sbnd,.sbna,.sbnn,.txt,.css,.svg,.png,.jpg,.jpeg,.webp,.json,.geojson';
    tools.append(input);
    async function loadSources(sources, incomingAssets, stillWanted = () => true, approvedContent = contentState()) {
        const operation = ++openGeneration;
        let encoded;
        try {
            encoded = await Promise.all([...(incomingAssets ?? [])].filter(([id]) => !sources.files.some(file => file.id === id)).map(async ([id, file]) => encodeDraftAsset(id, file.type, new Uint8Array(await file.arrayBuffer()))));
        }
        catch (error) {
            if (operation === openGeneration)
                showError(error);
            return false;
        }
        if (operation !== openGeneration || !stillWanted())
            return false;
        if (contentState() !== approvedContent) {
            if (!await confirmReplace())
                return false;
            if (operation !== openGeneration || !stillWanted())
                return false;
        }
        clearRecovery();
        resetSession();
        replacing = true;
        files.clear();
        assets.clear();
        draftAssets = encoded;
        for (const [id, file] of incomingAssets ?? [])
            assets.set(id, file);
        for (const file of sources.files)
            files.set(file.id, { ...file, revision: String(++sequence) });
        lastOpened = { sources, assets: new Map(incomingAssets ?? []) };
        entry = documentEntry = sources.entry;
        refreshFiles();
        editor.value = files.get(entry)?.text ?? '';
        editorDirty = false;
        sourceConflict = false;
        pendingDocument = true;
        editGeneration++;
        renderDiagnostics([]);
        markClean();
        return true;
    }
    async function readFiles(selected) {
        let operation = ++openGeneration;
        const approvedContent = contentState();
        try {
            const loaded = [], selectedAssets = new Map();
            for (const file of Array.from(selected)) {
                const id = normalizeLocation(file.webkitRelativePath || file.name);
                if (selectedAssets.has(id))
                    throw Error('Duplicate selected file: ' + id);
                selectedAssets.set(id, file);
                if (!/\.(sbnd|sbna|sbnn|txt|css)$/i.test(id))
                    continue;
                if (file.size > 16 * 1024 * 1024)
                    throw Error('Source exceeds the 16 MiB per-file budget');
                const bytes = new Uint8Array(await file.arrayBuffer());
                if (operation !== openGeneration)
                    return;
                const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
                loaded.push({ id, text, revision: '0', encoding: 'utf-8', writable: true, originalBytes: bytes });
            }
            // The entry is an SBN file; SBNA and SBNN companions (by their version line) are only included.
            const companion = (text) => /^\uFEFF?(?:\s*(?:\/\/.*)?\n)*\s*version\s+["']?sbn[an]_v1\.00/.test(text);
            const sources = loaded.filter(file => !/\.css$/i.test(file.id)), root = sources.find(file => !companion(file.text)) ?? sources[0];
            if (!root)
                throw Error('Select at least one SBN source file (.sbnd)');
            if (operation !== openGeneration)
                return;
            if (!await loadSources({ entry: root.id, files: loaded }, selectedAssets, () => true, approvedContent))
                return;
            const opening = operation = openGeneration + 1;
            const loadedContent = contentState();
            await open(true);
            if (opening !== openGeneration)
                return;
            if (contentState() === loadedContent)
                markClean();
            rememberRecent(entry.split('/').at(-1) ?? entry, workingSources());
            toast(t('shell.opened', { name: entry }));
        }
        catch (error) {
            if (operation === openGeneration)
                throw error;
        }
    }
    // Confirm before replacing unsaved work (Load sample, Open files, New). Returns true when the caller may proceed.
    const confirmReplace = (includeRecovery = true) => new Promise(resolve => {
        if ((!dirty && (!includeRecovery || !pendingRecovery)) || !isDesigner) {
            resolve(true);
            return;
        }
        let decided = false;
        const dialog = createStandardDialog(doc.body, { title: t('shell.replace.title'), applyLabel: t('shell.replace.apply'), cancelLabel: t('shell.replace.cancel'), onApply() { decided = true; }, onClose() { setTimeout(() => resolve(decided), 0); } });
        const text = doc.createElement('p');
        text.textContent = t('shell.replace.text');
        dialog.body.append(text);
        const downloadFirst = doc.createElement('button');
        downloadFirst.type = 'button';
        downloadFirst.textContent = t('shell.replace.download');
        downloadFirst.addEventListener('click', () => { Promise.resolve().then(downloadSource).catch(showError); });
        dialog.footer.prepend(downloadFirst);
    });
    const openFiles = async () => { if (await confirmReplace())
        input.click(); };
    input.addEventListener('change', () => {
        if (input.files)
            void readFiles(input.files).catch(showError);
    });
    const newDocument = async () => {
        if (!await confirmReplace())
            return;
        if (!await loadSources({ entry: 'main.sbnd', files: [{ id: 'main.sbnd', text: '', revision: '0', encoding: 'utf-8', writable: true }] }))
            return;
        input.value = '';
        viewSelect.replaceChildren();
        const currentViewer = viewer, operation = openGeneration + 1, emptyContent = contentState();
        await open(true);
        if (!currentViewer || viewer !== currentViewer || operation !== openGeneration)
            return;
        if (contentState() !== emptyContent)
            return;
        markClean();
        factories.newDiagram?.(currentViewer, async (text) => {
            if (viewer !== currentViewer || operation !== openGeneration || contentState() !== emptyContent)
                throw Error('This document has changed. Start a new document again.');
            editor.value = text;
            editGeneration++;
            editorDirty = true;
            const creating = openGeneration + 1;
            await open(true);
            if (viewer !== currentViewer || creating !== openGeneration)
                throw Error('This document is no longer open.');
            setDirty(true);
            scheduleDraft();
        });
        notify(t('shell.newdoc.prompt'));
    };
    const catalogue = () => { const site = host?.SBN_WEBSITE_CATALOGUE; return site && Array.isArray(site.corpus) ? site.corpus : []; };
    const loadSampleScript = (sampleEntry) => new Promise((resolve, reject) => {
        if (!host || !catalogue().some(sample => sample.entry === sampleEntry)) {
            reject(Error('Unknown sample'));
            return;
        }
        const script = doc.createElement('script');
        const previous = host.SBN_SITE_INITIAL;
        script.src = new URL('../' + sampleEntry + '.js', host.location.href).href;
        script.onload = () => { const initial = host.SBN_SITE_INITIAL; script.remove(); if (previous !== undefined)
            host.SBN_SITE_INITIAL = previous;
        else
            delete host.SBN_SITE_INITIAL; if (!initial?.sources)
            reject(Error('The sample did not supply sources'));
        else
            resolve(initial); };
        script.onerror = () => { script.remove(); reject(Error('Unable to load the sample ' + sampleEntry)); };
        doc.body.append(script);
    });
    // File > Import > From Mermaid…: convert, open the SBN as a new document, then show what was not carried exactly.
    const importMermaid = async () => {
        const convert = factories.fromMermaid;
        if (!convert || !await confirmReplace())
            return;
        let wanted = true;
        const dialog = createStandardDialog(doc.body, { title: t('shell.mermaid.title'), applyLabel: t('shell.mermaid.apply'), onClose() { wanted = false; }, async onApply() {
                const result = await convert(text.value);
                if (!result.sbn)
                    throw Error(result.report.map(note => note.message).join(' · ') || 'Nothing to convert.');
                if (!await loadSources({ entry: 'main.sbnd', files: [{ id: 'main.sbnd', text: result.sbn, revision: '0', encoding: 'utf-8', writable: true }] }, undefined, () => wanted))
                    return;
                await open(true);
                toast(t('shell.mermaid.converted', { diagram: result.diagram, profile: String(result.profile) }));
                if (result.report.length) {
                    const report = createStandardDialog(doc.body, { title: t('shell.mermaid.report.title'), modal: false });
                    const intro = doc.createElement('p');
                    intro.textContent = t('shell.mermaid.report.intro');
                    report.body.append(intro);
                    const list = doc.createElement('ul');
                    for (const note of result.report) {
                        const item = doc.createElement('li');
                        item.textContent = note.line ? t('shell.mermaid.report.line', { line: String(note.line), message: note.message, kind: note.kind }) : t('shell.mermaid.report.item', { message: note.message, kind: note.kind });
                        list.append(item);
                    }
                    report.body.append(list);
                }
            } });
        const label = doc.createElement('label');
        label.textContent = t('shell.mermaid.label');
        const text = doc.createElement('textarea');
        text.rows = 12;
        text.dir = 'ltr';
        text.spellcheck = false;
        text.placeholder = 'flowchart LR\n    A[Start] --> B[Finish]';
        label.append(text);
        const pick = doc.createElement('input');
        pick.type = 'file';
        pick.accept = '.mmd,.mermaid,.md,.txt,text/plain';
        pick.hidden = true;
        const openFile = doc.createElement('button');
        openFile.type = 'button';
        openFile.textContent = t('shell.mermaid.openFile');
        openFile.addEventListener('click', () => pick.click());
        pick.addEventListener('change', () => { const file = pick.files?.[0]; if (file)
            void file.text().then(value => { text.value = value.replace(/^[\s\S]*?```mermaid\n([\s\S]*?)```[\s\S]*$/, '$1'); }); });
        const note = doc.createElement('p');
        note.textContent = t('shell.mermaid.note');
        dialog.body.append(label, openFile, pick, note);
        text.focus();
    };
    const openSampleDialog = async () => {
        if (!await confirmReplace())
            return;
        let chosen = { kind: 'starter', name: 'ERD whiteboard' };
        let sampleOpen = true;
        const dialog = createStandardDialog(doc.body, { title: t('shell.sample.title'), applyLabel: t('shell.button.open'), onClose() { sampleOpen = false; }, async onApply() {
                const approvedContent = contentState();
                if (chosen.kind === 'starter') {
                    if (!await loadSources({ entry: 'main.sbnd', files: [{ id: 'main.sbnd', text: examples[chosen.name], revision: '0', encoding: 'utf-8', writable: true }] }, undefined, () => sampleOpen))
                        return;
                }
                else {
                    const operation = ++openGeneration;
                    const initial = await loadSampleScript(chosen.entry);
                    if (operation !== openGeneration || !sampleOpen)
                        return;
                    if (!await loadSources(initial.sources, new Map(Object.entries(initial.assets ?? {}).map(([id, asset]) => [id, new File([asset.text], id, { type: asset.mime })])), () => sampleOpen, approvedContent))
                        return;
                }
                const operation = openGeneration + 1;
                const loadedContent = contentState();
                await open(true);
                if (operation !== openGeneration || !sampleOpen)
                    return;
                if (contentState() === loadedContent)
                    markClean();
                rememberRecent(chosen.kind === 'starter' ? starterName(chosen.name) : chosen.title, workingSources());
                toast(t('shell.opened.sample', { name: chosen.kind === 'starter' ? starterName(chosen.name) : chosen.title }));
            } });
        const search = doc.createElement('input');
        search.type = 'search';
        search.placeholder = t('shell.sample.filter');
        search.setAttribute('aria-label', t('shell.sample.filter'));
        dialog.body.append(search);
        const list = doc.createElement('div');
        list.className = 'app-samples';
        list.setAttribute('role', 'listbox');
        dialog.body.append(list);
        const hint = doc.createElement('p');
        hint.textContent = t('shell.sample.hint');
        dialog.body.append(hint);
        const render = () => {
            const q = search.value.trim().toLowerCase();
            list.replaceChildren();
            const section = (title) => { const head = doc.createElement('div'); head.className = 'app-menu-head'; head.textContent = title; list.append(head); };
            const option = (label, detail, value, pressed) => {
                const item = doc.createElement('button');
                item.type = 'button';
                item.setAttribute('role', 'option');
                item.setAttribute('aria-pressed', String(pressed));
                item.setAttribute('aria-selected', String(pressed));
                item.append(doc.createTextNode(label));
                if (detail) {
                    const small = doc.createElement('small');
                    small.textContent = detail;
                    item.append(small);
                }
                item.addEventListener('click', () => { chosen = value; render(); });
                item.addEventListener('dblclick', () => { chosen = value; dialog.applyButton?.click(); });
                list.append(item);
            };
            const starters = Object.keys(examples).filter(name => !q || starterName(name).toLowerCase().includes(q));
            if (starters.length) {
                section(t('shell.sample.starters'));
                for (const name of starters)
                    option(starterName(name), t('shell.sample.starter'), { kind: 'starter', name }, chosen.kind === 'starter' && chosen.name === name);
            }
            const corpus = catalogue().filter(item => !q || `${item.title} ${item.entry} ${(item.views ?? []).map(v => v.profile).join(' ')}`.toLowerCase().includes(q));
            if (corpus.length) {
                section(t('shell.sample.fieldGuide'));
                for (const item of corpus.slice(0, 200))
                    option(item.title ?? item.entry, t('shell.sample.views', { count: (item.views ?? []).length, profile: (item.views ?? [])[0]?.profile ?? '' }), { kind: 'catalogue', entry: item.entry, title: item.title ?? item.entry }, chosen.kind === 'catalogue' && chosen.entry === item.entry);
            }
            if (!starters.length && !corpus.length) {
                const empty = doc.createElement('p');
                empty.textContent = t('shell.sample.none');
                list.append(empty);
            }
        };
        search.addEventListener('input', render);
        render();
    };
    doc.addEventListener('sbn:open-sample', () => { void openSampleDialog().catch(showError); });
    doc.addEventListener('sbn:open-files', () => { void openFiles().catch(showError); });
    doc.addEventListener('sbn:new-document', () => { void newDocument().catch(showError); });
    labelled('shell.field.file', fileSelect);
    const viewSelect = doc.createElement('select');
    setLabel(viewSelect, 'shell.view.select', 'aria-label');
    setLabel(viewSelect, 'shell.view.select.title', 'title');
    if (!isVerifier)
        labelled('shell.field.view', viewSelect);
    viewSelect.addEventListener('change', () => {
        if (viewer && viewSelect.value)
            void viewer.navigate({ kind: 'fit-view', target: JSON.parse(viewSelect.value) }).catch(showError);
    });
    fileSelect.addEventListener('change', () => {
        if (editorDirty) {
            fileSelect.value = entry;
            showError(t('shell.file.switchBlocked'));
            return;
        }
        entry = fileSelect.value;
        editor.value = files.get(entry)?.text ?? '';
        refreshSourceState();
        validateSoon();
    });
    const level = doc.createElement('select');
    setLabel(level, 'shell.level.label', 'aria-label');
    for (const value of ['decode', 'structural', 'semantic', 'review', 'publication']) {
        const option = doc.createElement('option');
        option.value = value;
        option.textContent = value;
        level.append(option);
    }
    level.value = 'semantic';
    const purpose = doc.createElement('input');
    purpose.value = 'design';
    setLabel(purpose, 'shell.purpose.label', 'aria-label');
    purpose.size = 12;
    if (isVerifier) {
        labelled('shell.field.level', level);
        labelled('shell.field.purpose', purpose);
    }
    const spacer = doc.createElement('span');
    spacer.className = 'app-spacer';
    tools.append(spacer);
    const dirtyLabel = doc.createElement('span');
    dirtyLabel.className = 'app-dirty';
    dirtyLabel.setAttribute('aria-live', 'polite');
    // Primary action: in the designer it lives beside the source it applies to; viewer/verifier keep it in the tools row.
    const applyHost = isDesigner ? sourceToolbar : tools;
    // In the designer the text is live both ways, so there is no Apply button (Ctrl+Enter still applies at once).
    const applyButton = makeButton(isVerifier ? 'shell.button.verify' : factories.mode === 'viewer' ? 'shell.button.open' : 'shell.button.apply', () => open(), applyHost);
    setLabel(applyButton, isVerifier ? 'shell.button.verify.title' : 'shell.button.open.title', 'title');
    if (isDesigner)
        applyButton.hidden = true;
    const copyButton = makeButton('shell.button.copy', () => copySource(), isDesigner ? sourceToolbar : tools);
    setLabel(copyButton, 'shell.button.copy.title', 'title');
    async function copySource() {
        const text = editor.value;
        try {
            await navigator.clipboard.writeText(text);
        }
        catch {
            // file:// pages may not expose the asynchronous clipboard: fall back to a selection copy.
            const start = editor.selectionStart, end = editor.selectionEnd;
            editor.focus();
            editor.select();
            const copied = doc.execCommand?.('copy');
            editor.setSelectionRange(start, end);
            if (!copied) {
                notify(t('shell.copy.unavailable'));
                return;
            }
        }
        notify(t('shell.copy.done'));
    }
    if (isDesigner) {
        const reload = makeButton('shell.button.reload', () => {
            const current = viewer && factories.getRuntime?.(viewer).sources();
            if (current) {
                syncSources(current);
                notify(t('shell.reload.done'));
            }
        }, sourceToolbar);
        setLabel(reload, 'shell.button.reload.title', 'title');
        sourceToolbar.append(dirtyLabel);
    }
    const cancelButton = makeButton('shell.button.cancel', () => {
        if (cancellation) {
            cancellation.aborted = true;
            for (const listener of cancellation.listeners)
                listener();
            notify(t('shell.cancel.requested'));
        }
    }, isDesigner ? sourceToolbar : tools);
    setLabel(cancelButton, 'shell.button.cancel.title', 'title');
    cancelButton.hidden = true;
    const download = (name, blob) => { const url = URL.createObjectURL(blob), a = doc.createElement('a'); a.href = url; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); toast(t('shell.download.toast', { name })); notify(t('shell.download.status', { name })); };
    const downloadSource = async () => {
        if (isVerifier) {
            if (!lastReport)
                throw Error('Verify a document first');
            download('sbn-verification.json', new Blob([JSON.stringify(lastReport, null, 2)], { type: 'application/json' }));
            return;
        }
        const source = workingSources(), saved = contentState(), generation = editGeneration, currentViewer = viewer;
        if (designer && !editorDirty && !sourceConflict && !pendingDocument) {
            const artifacts = await designer.save();
            if (viewer !== currentViewer)
                return;
            for (const artifact of artifacts)
                download(artifact.name, artifact.blob);
        }
        else {
            for (const file of source.files)
                download(file.id, new Blob([file.originalBytes ? new Uint8Array(file.originalBytes) : file.text], { type: 'text/plain;charset=utf-8' }));
        }
        if (generation === editGeneration && saved === contentState()) {
            cleanState = saved;
            setDirty(false);
        }
        rememberRecent(documentEntry.split('/').at(-1) ?? documentEntry, source);
        // Retain a recovery copy: the browser cannot confirm the download reached disk.
        persistDraft();
    };
    /** Export uses the capture scope chosen in Document › Capture scope (the current view by default). */
    let captureScope = 'view';
    const captureTarget = () => {
        if (captureScope === 'selection') {
            const selected = findUICommand(surface, 'view.selection')?.value?.();
            if (selected)
                return { kind: 'item', target: JSON.parse(selected) };
        }
        if (captureScope === 'workarea' && !standaloneDocument() || !viewSelect.value)
            return { kind: 'workarea' };
        return { kind: 'view', target: JSON.parse(viewSelect.value) };
    };
    const exportAs = (format) => async () => {
        if (!viewer)
            throw Error('Open a document first');
        const result = await viewer.capture({ scope: captureTarget(), format, extent: 'content', includePreview: false, partial: format === 'svg' ? 'label' : 'reject', stale: 'reject' });
        if (!result.ok)
            throw Error(result.diagnostics.map(d => d.message).join('; ') || result.reason);
        for (const artifact of result.artifacts)
            download(artifact.name, artifact.blob);
    };
    const downloadAssets = () => {
        const supplied = [...assets].filter(([id]) => !files.has(id));
        if (!supplied.length) {
            toast(t('shell.assets.none'));
            return;
        }
        for (const [id, file] of supplied)
            download(id.split('/').at(-1) ?? id, file);
    };
    /** One .zip with every source file and supplied asset, for keeping or sending the whole document. */
    const saveBundle = async () => {
        if (isVerifier)
            throw Error('Bundles are for documents; use Download report.');
        const currentViewer = viewer, entries = [];
        if (designer && !editorDirty && !sourceConflict && !pendingDocument) {
            for (const artifact of await designer.save())
                entries.push({ name: artifact.name, bytes: new Uint8Array(await artifact.blob.arrayBuffer()) });
        }
        else
            for (const file of workingSources().files)
                entries.push({ name: file.id, bytes: file.originalBytes ? new Uint8Array(file.originalBytes) : new TextEncoder().encode(file.text) });
        if (viewer !== currentViewer)
            return;
        for (const [id, file] of assets)
            if (!files.has(id) && !entries.some(entry => entry.name === id))
                entries.push({ name: id, bytes: new Uint8Array(await file.arrayBuffer()) });
        const base = documentEntry.split('/').at(-1)?.replace(/\.sbnd$/i, '') || 'document';
        const { zipFiles } = await import('./zip.js');
        if (viewer !== currentViewer)
            return;
        download(base + '.zip', zipFiles(entries));
        persistDraft();
    };
    function showShortcuts() {
        const dialog = createStandardDialog(doc.body, { title: t('shell.menu.shortcuts') });
        const dl = doc.createElement('dl');
        dl.className = 'app-shortcuts';
        const rows = [['Ctrl+Z / Ctrl+Shift+Z or Ctrl+Y', t('shell.shortcuts.undo')], ['Ctrl+X / Ctrl+C / Ctrl+V', t('shell.shortcuts.clipboard')], ['Ctrl+Shift+V / Ctrl+Alt+V', t('shell.shortcuts.pasteVariants')], ['Ctrl+D', t('shell.shortcuts.duplicate')], ['Delete', t('shell.shortcuts.delete')], [t('shell.shortcuts.k.arrowKeys'), t('shell.shortcuts.arrows')], ['Enter', t('shell.shortcuts.enter')], ['Escape', t('shell.shortcuts.escape')], ['Ctrl+= / Ctrl+− / Ctrl+0', t('shell.shortcuts.zoomKeys')], ['Shift+1 / Shift+2 / Shift+3', t('shell.shortcuts.fit')], ['Alt+← / Alt+→', t('shell.shortcuts.position')], ['+ / − / 0', t('shell.shortcuts.plusMinus')], [t('shell.shortcuts.k.mouseWheel'), t('shell.shortcuts.wheel')], ['A', t('shell.shortcuts.add')], ['C', t('shell.shortcuts.connect')], ['P', t('shell.shortcuts.properties')], ['F2', t('shell.shortcuts.rename')], [t('shell.shortcuts.k.doubleClick'), t('shell.shortcuts.doubleClick')], [t('shell.shortcuts.k.rightClick'), t('shell.shortcuts.context')], ['Ctrl+Enter', t('shell.shortcuts.apply')], ['Ctrl+S / Ctrl+Shift+S', t('shell.shortcuts.save')], ['Ctrl+O', t('shell.shortcuts.open')], ['Ctrl+Alt+N', t('shell.shortcuts.new')], ['Ctrl+F', t('shell.shortcuts.find')], ['Ctrl+\\', t('shell.shortcuts.drawer')], ['Ctrl+I', t('shell.shortcuts.inspector')], ['Ctrl+Shift+E', t('shell.shortcuts.navigator')], ['Ctrl+E / Ctrl+P', t('shell.shortcuts.export')], ['F1', t('shell.shortcuts.guide')], [t('shell.shortcuts.k.escThenTab'), t('shell.shortcuts.leave')], ['?', t('shell.shortcuts.list')]];
        for (const [keys = '', text = ''] of rows) {
            const dt = doc.createElement('dt'), dd = doc.createElement('dd');
            dt.textContent = keys;
            dd.textContent = text;
            dl.append(dt, dd);
        }
        dialog.body.append(dl);
    }
    doc.addEventListener('sbn:shortcuts', showShortcuts);
    // ----- Source diagnostics (inline) -----
    const lineOf = (text, offset) => text.slice(0, Math.max(0, offset)).split('\n').length;
    const renderDiagnostics = (items) => {
        diagnosticsList.replaceChildren();
        const problems = items.filter(d => d.severity === 'error' || d.severity === 'warning').slice(0, 20);
        editor.setAttribute('aria-invalid', String(problems.some(d => d.severity === 'error')));
        for (const d of problems) {
            const row = doc.createElement('button');
            row.type = 'button';
            row.setAttribute('role', 'listitem');
            const offset = d.source && (d.source.file === entry || !d.source.file) ? Number(d.source.start) : undefined;
            const line = offset !== undefined && Number.isFinite(offset) ? lineOf(editor.value, offset) : undefined;
            const where = doc.createElement('b');
            if (line)
                setLabel(where, 'shell.diag.line', 'text', { line: String(line) });
            else
                setLabel(where, d.severity === 'error' ? 'shell.diag.error' : 'shell.diag.warning');
            row.append(where, doc.createTextNode(diagnosticText(d)));
            if (offset !== undefined && Number.isFinite(offset))
                setLabel(row, 'shell.diag.goto', 'title');
            else
                row.title = d.code ?? '';
            row.addEventListener('click', () => { if (offset !== undefined && Number.isFinite(offset)) {
                editor.focus();
                editor.setSelectionRange(offset, offset);
                const before = editor.value.slice(0, offset).split('\n').length;
                editor.scrollTop = Math.max(0, (before - 4) * 19.2);
            } });
            diagnosticsList.append(row);
        }
    };
    let validateTimer;
    const validateNow = () => {
        if (isVerifier)
            return;
        try {
            const decoded = decodeSources(workingSources());
            renderDiagnostics(decoded.diagnostics);
            if (isDesigner && designer && editorDirty && !pendingDocument && !replacing && !decoded.diagnostics.some(d => d.severity === 'error'))
                void liveApply();
        }
        catch {
            /* validation is advisory */
        }
    };
    // Valid text applies itself after a short pause, as one undoable source edit.
    async function liveApply() {
        if (liveApplying) {
            validateSoon();
            return;
        }
        liveApplying = true;
        try {
            await open(false, true);
        }
        catch (error) {
            notify(error instanceof Error ? error.message : String(error));
        }
        finally {
            liveApplying = false;
        }
    }
    const validateSoon = () => { clearTimeout(validateTimer); validateTimer = setTimeout(validateNow, 600); };
    editor.addEventListener('input', () => { editorDirty = true; editGeneration++; setDirty(contentState() !== cleanState); validateSoon(); scheduleDraft(); });
    // ----- Autosave (designer): the working document is kept in this browser and offered back on the next visit -----
    let draftTimer;
    function persistDraft() {
        if (!isDesigner || pendingRecovery || replacing)
            return;
        try {
            const source = workingSources();
            const snapshot = { ...source, files: source.files.map(({ id, text, writable }) => ({ id, text, writable, revision: 'recovered', encoding: 'utf-8' })), version: 1, savedAt: new Date().toISOString(), assets: draftAssets };
            localStorage.setItem(DRAFT_KEY, JSON.stringify(snapshot));
            setLabel(savedIndicator, 'shell.draft.kept', 'text', { time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) });
        }
        catch {
            setLabel(savedIndicator, 'shell.draft.unavailable');
        }
    }
    function scheduleDraft() {
        if (!isDesigner || pendingRecovery || replacing)
            return;
        clearTimeout(draftTimer);
        draftTimer = setTimeout(persistDraft, 800);
    }
    const assetProvider = { async read(id) {
            let location = id;
            try {
                const parts = JSON.parse(id);
                if (Array.isArray(parts)) {
                    const recordId = String(parts[1]);
                    const snapshot = viewer && factories.getRuntime?.(viewer).snapshot();
                    const bundle = snapshot?.normalized;
                    const record = bundle?.files?.find(f => f.location === parts[0])?.document.assets?.find(a => a.id === recordId || a.name === recordId);
                    location = record && typeof record.path === 'string' ? record.path : normalizeLocation(recordId, String(parts[0]));
                }
            }
            catch { }
            const file = assets.get(location);
            if (!file)
                throw Error('Local asset was not supplied: ' + location);
            const bytes = new Uint8Array(await file.arrayBuffer());
            const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
            return { bytes, mime: file.type || (/\.svg$/i.test(location) ? 'image/svg+xml' : /\.css$/i.test(location) ? 'text/css' : /\.(geojson|json)$/i.test(location) ? 'application/geo+json' : 'application/octet-stream'), hash: Array.from(digest, b => b.toString(16).padStart(2, '0')).join('') };
        } };
    let unsubscribe;
    function attachViewer() {
        if (!factories.viewer)
            return;
        const attached = factories.viewer(surface, { runtimeOptions: factories.options(), assets: assetProvider, ...(diagramOnly ? { controls: 'host' } : {}) });
        viewer = attached;
        attached.setReaderTheme(readerTheme());
        if (factories.designer)
            designer = factories.designer(attached);
        attached.subscribe(event => {
            if (attached === viewer && event.kind === 'diagnostics' && event.diagnostics?.length)
                notify(event.diagnostics.map(diagnosticText).join(' · '));
        });
        const runtime = factories.getRuntime?.(attached);
        unsubscribe = runtime?.subscribe(event => {
            if (attached !== viewer || event.kind !== 'revision')
                return;
            const source = runtime.sources();
            if (!source)
                return;
            if (editorDirty && liveApplying)
                validateSoon();
            else if (editorDirty) {
                sourceConflict = true;
                notify(t('shell.status.conflict'));
            }
            else
                syncSources(source);
            const views = refreshViews(true);
            if (views?.newView) {
                viewSelect.value = views.newView;
                void attached.navigate({ kind: 'fit-view', target: JSON.parse(views.newView) }).catch(showError);
            }
            else if (views && [...viewSelect.options].some(option => option.value === views.previousView))
                viewSelect.value = views.previousView;
            if (!replacing) {
                setDirty(contentState() !== cleanState);
                if (dirty)
                    scheduleDraft();
            }
        });
    }
    function resetSession() {
        openGeneration++;
        clearTimeout(validateTimer);
        clearTimeout(draftTimer);
        if (cancellation) {
            cancellation.aborted = true;
            for (const listener of cancellation.listeners)
                listener();
        }
        unsubscribe?.();
        unsubscribe = undefined;
        // Detached viewer panels belong to the old session: bring them home before it closes.
        for (const id of ['inspector', 'palette', 'navigator'])
            detachedPanels.get(id)?.dock();
        designer?.destroy();
        viewer?.destroy();
        designer = undefined;
        viewer = undefined;
        lastReport = undefined;
        knownViewKeys = new Set();
        viewSelect.replaceChildren();
        attachViewer();
    }
    function syncSources(source) {
        files.clear();
        for (const file of source.files)
            files.set(file.id, file);
        documentEntry = source.entry;
        if (!files.has(entry))
            entry = source.entry;
        refreshFiles();
        replaceKeepingCaret(editor, files.get(entry)?.text ?? '');
        editorDirty = false;
        sourceConflict = false;
        renderDiagnostics([]);
    }
    let knownViewKeys = new Set();
    function refreshViews(selectNew = true) {
        if (!viewer)
            return;
        const runtime = factories.getRuntime?.(viewer);
        const previousView = viewSelect.value;
        viewSelect.replaceChildren();
        const bundle = runtime?.snapshot()?.normalized;
        const keys = new Set();
        let added;
        for (const file of bundle?.files ?? [])
            for (const view of file.document.views ?? []) {
                if (standaloneDocument() && viewSelect.options.length)
                    continue;
                const option = doc.createElement('option');
                option.value = JSON.stringify({ file: file.location, id: view.id });
                option.textContent = view.title ?? view.name ?? view.id;
                viewSelect.append(option);
                keys.add(option.value);
                if (!knownViewKeys.has(option.value))
                    added = option.value;
            }
        const newView = selectNew && knownViewKeys.size && added && !knownViewKeys.has(added) ? added : undefined;
        knownViewKeys = keys;
        viewSelect.parentElement.hidden = standaloneDocument() || viewSelect.options.length < 2;
        return { previousView, newView };
    }
    attachViewer();
    window.addEventListener('pagehide', () => { clearTimeout(draftTimer); clearTimeout(validateTimer); if (dirty)
        persistDraft(); unsubscribe?.(); designer?.destroy(); viewer?.destroy(); verifier?.destroy(); }, { once: true });
    window.addEventListener('beforeunload', event => { if (isDesigner && dirty) {
        event.preventDefault();
        event.returnValue = '';
    } });
    function renderReport(report) {
        surface.replaceChildren();
        const body = doc.createElement('div');
        body.className = 'app-report';
        const heading = doc.createElement('h2');
        heading.textContent = t(report.reviewEligible ? 'shell.report.eligible' : 'shell.report.notEstablished', { outcome: report.outcome });
        body.append(heading);
        const detail = doc.createElement('p');
        detail.textContent = t('shell.report.detail', { level: report.level, checked: String(report.coverage.checked.length), ms: String(Math.round(report.stats.elapsedMs)) });
        body.append(detail);
        const search = doc.createElement('input');
        search.placeholder = t('shell.report.filter');
        search.setAttribute('aria-label', t('shell.report.filter'));
        body.append(search);
        const table = doc.createElement('table');
        body.append(table);
        const fill = () => {
            table.replaceChildren();
            for (const diagnostic of report.diagnostics.filter(d => (d.code + ' ' + d.message).toLowerCase().includes(search.value.toLowerCase()))) {
                const row = doc.createElement('tr');
                for (const text of [diagnostic.severity, diagnostic.code, diagnosticText(diagnostic), diagnostic.source ? diagnostic.source.file + ':' + diagnostic.source.start : '']) {
                    const cell = doc.createElement('td');
                    cell.textContent = text;
                    row.append(cell);
                }
                table.append(row);
            }
        };
        search.addEventListener('input', fill);
        fill();
        surface.append(body);
    }
    async function open(replace = false, live = false) {
        const operation = ++openGeneration, bufferGeneration = editGeneration;
        const currentViewer = viewer, currentDesigner = designer;
        try {
            replace = replace || pendingDocument;
            if (sourceConflict && !replace)
                throw Error('The diagram changed since this source edit began. Copy your text, then Reload source and reconcile your edit.');
            const old = files.get(entry);
            if (old?.text !== editor.value)
                files.set(entry, { id: entry, text: editor.value, revision: String(++sequence), encoding: 'utf-8', writable: old?.writable ?? true });
            const source = workingSources();
            if (cancellation) {
                cancellation.aborted = true;
                for (const listener of cancellation.listeners)
                    listener();
            }
            cancellation = { aborted: false, listeners: new Set() };
            const current = cancellation;
            const cancel = { get aborted() { return current.aborted; }, onAbort(handler) { current.listeners.add(handler); return () => { current.listeners.delete(handler); }; } };
            notify(t('shell.status.working'));
            cancelButton.hidden = false;
            await new Promise(resolve => setTimeout(resolve, 0));
            if (operation !== openGeneration)
                return;
            if (factories.mode === 'verifier') {
                const report = await verifier.verifySources(source, { scope: { kind: 'workarea' }, purpose: purpose.value, level: level.value, cancel });
                if (operation !== openGeneration)
                    return;
                lastReport = report;
                renderDiagnostics(report.diagnostics.filter(d => d.source));
                renderReport(lastReport);
                notify(t(bufferGeneration !== editGeneration ? 'shell.status.verificationStale' : 'shell.status.verification', { outcome: lastReport.outcome }));
            }
            else if (currentViewer) {
                const runtime = factories.getRuntime?.(currentViewer), currentSources = runtime?.sources();
                if (!replace && currentDesigner && currentSources && currentSources.entry === documentEntry && currentSources.files.length === source.files.length && currentSources.files.every(f => source.files.some(next => next.id === f.id))) {
                    // The shared live-source core: one undoable edit-source command.
                    editorDirty = false;
                    // Loaded on demand: the viewer and verifier never load designer code.
                    const { applySourceTexts } = await import('../../designer/src/live-source.js');
                    const result = await applySourceTexts(currentDesigner, runtime, new Map(source.files.map(file => [file.id, file.text])), () => operation === openGeneration && bufferGeneration === editGeneration, { cancel });
                    if (operation !== openGeneration)
                        return;
                    if (result.kind === 'superseded') {
                        editorDirty = true;
                        if (live) {
                            validateSoon();
                            return;
                        }
                        notify(t('shell.status.superseded'));
                        return;
                    }
                    if (result.kind === 'rejected') {
                        editorDirty = true;
                        renderDiagnostics(result.diagnostics);
                        throw Error(result.diagnostics.map(d => d.message).join('; '));
                    }
                }
                else {
                    editorDirty = false;
                    const result = await currentViewer.open(source, { cancel });
                    if (operation !== openGeneration)
                        return;
                    renderDiagnostics(result.diagnostics);
                    if (result.diagnostics.some(d => d.severity === 'error'))
                        throw Error(result.diagnostics.map(d => d.message).join(' · '));
                }
                if (operation !== openGeneration)
                    return;
                if (bufferGeneration !== editGeneration) {
                    if (live) {
                        editorDirty = true;
                        validateSoon();
                        return;
                    }
                    sourceConflict = true;
                    notify(t('shell.status.retained'));
                    return;
                }
                const openedSources = runtime?.sources();
                if (openedSources)
                    syncSources(openedSources);
                pendingDocument = false;
                const views = refreshViews(false);
                const previousView = views?.previousView;
                // A deep link's view (?view=) wins on the first open; after that the reader's own choice is kept.
                // The previous value alone is not a choice: rebuilding the list selects its first view.
                const requested = requestedView;
                const chosen = (requested ? [...viewSelect.options].find(o => JSON.parse(o.value).id === requested) : undefined) ?? [...viewSelect.options].find(o => o.value === previousView) ?? viewSelect.options[0];
                requestedView = undefined;
                if (chosen) {
                    viewSelect.value = chosen.value;
                    await currentViewer.navigate({ kind: 'fit-view', target: JSON.parse(chosen.value) });
                }
                if (operation !== openGeneration)
                    return;
                replacing = false;
                if (replace)
                    factories.ready?.({ viewer: currentViewer, ...(currentDesigner ? { designer: currentDesigner } : {}) });
                {
                    const key = `shell.status.ready.${factories.edition === 'complete' ? 'complete' : 'native'}.${factories.mode}`;
                    notify(t(key), key);
                }
            }
        }
        catch (error) {
            // A New/open action invalidates results and errors from the old session.
            if (operation === openGeneration) {
                if (bufferGeneration === editGeneration)
                    editorDirty = true;
                throw error;
            }
        }
        finally {
            if (operation === openGeneration) {
                cancelButton.hidden = true;
                replacing = false;
            }
        }
    }
    // Source editor keys: Tab indents; Escape then Tab leaves; Ctrl+Enter applies.
    let escapeArmed = 0;
    editor.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            escapeArmed = Date.now();
            notify(t('shell.status.escape'));
            return;
        }
        if (event.key === 'Tab' && !editor.readOnly) {
            if (Date.now() - escapeArmed < 3000) {
                escapeArmed = 0;
                return; // let the browser move focus
            }
            event.preventDefault();
            const start = editor.selectionStart;
            editor.setRangeText('    ', start, editor.selectionEnd, 'end');
            editorDirty = true;
            editGeneration++;
            setDirty(true);
            validateSoon();
            scheduleDraft();
        }
        if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !editor.readOnly) {
            event.preventDefault();
            void open().catch(showError);
        }
    });
    // ===== Menu bar, panels, view settings and shortcuts =====
    // Every edition shows the same menus in the same places; what this edition or mode
    // cannot do stays visible but disabled, with the reason, so nothing needs relearning.
    const command = (id) => findUICommand(surface, id);
    const runCommand = (id, argument) => {
        const found = command(id);
        if (!found || !commandEnabled(found))
            return false;
        Promise.resolve().then(() => found.run(argument)).catch(showError);
        return true;
    };
    const bus = (label, id, extra = {}) => ({
        label, ...(extra.shortcut ? { shortcut: extra.shortcut } : {}), hint: extra.hint ?? command(id)?.hint ?? t(viewer ? 'shell.hint.unavailable' : 'shell.hint.openFirst'),
        enabled: () => commandEnabled(command(id)), run: () => { runCommand(id, extra.argument); },
        ...(extra.checked ? { checked: extra.checked, radio: !!extra.radio } : {}),
    });
    const later = (label, shortcut) => ({ label, hint: t('shell.hint.later'), enabled: () => false, ...(shortcut ? { shortcut } : {}) });
    const separator = { kind: 'separator' };
    const heading = (label) => ({ kind: 'heading', label });
    const needsDesigner = (item) => isDesigner || item.kind === 'separator' || item.kind === 'heading' ? item : { ...item, enabled: () => false, hint: t('shell.hint.designerOnly') };
    function standaloneDocument() {
        const snapshot = viewer && factories.getRuntime?.(viewer)?.snapshot();
        return !!snapshot && listRecords(snapshot.normalized).some(record => record.kind === 'workarea' && record.file === snapshot.rootFile && record.record.mode === 'standalone');
    }
    // Items that make no sense for a standalone document; matched by their current-language label.
    const WORKAREA_ONLY = ['shell.menu.workareaSettings', 'shell.menu.addView', 'shell.menu.addDocumentView', 'shell.menu.newDocumentView', 'shell.menu.placeExisting', 'shell.menu.layers', 'shell.menu.regions', 'shell.menu.bookmarks', 'shell.menu.workareaDefaults', 'shell.menu.fitWorkarea', 'shell.menu.expandView', 'shell.menu.miniViews'];
    const documentItems = (items) => { if (!standaloneDocument())
        return items; const workareaOnly = new Set(WORKAREA_ONLY.map(key => t(key))); return items.filter(item => item.kind === 'separator' || !workareaOnly.has(item.label)); };
    // ----- Recent documents (kept only in this browser) -----
    const RECENT_KEY = 'sbn.recent.v1';
    function readRecent() { try {
        const list = JSON.parse(localStorage.getItem(RECENT_KEY) ?? '[]');
        return Array.isArray(list) ? list.filter(item => item && typeof item.title === 'string' && item.sources && Array.isArray(item.sources.files)) : [];
    }
    catch {
        return [];
    } }
    function rememberRecent(title, sources) {
        if (!isDesigner)
            return;
        try {
            const compact = { entry: sources.entry, files: sources.files.map(({ id, text, writable }) => ({ id, text, writable, revision: 'recent', encoding: 'utf-8' })) };
            if (compact.files.reduce((sum, file) => sum + file.text.length, 0) > 512 * 1024 || !compact.files.some(file => file.text.trim()))
                return;
            localStorage.setItem(RECENT_KEY, JSON.stringify([{ title, savedAt: new Date().toISOString(), sources: compact }, ...readRecent().filter(item => item.title !== title)].slice(0, 6)));
        }
        catch { /* Recent documents are optional. */ }
    }
    const openRecent = async (item) => {
        if (!await confirmReplace())
            return;
        if (!await loadSources(item.sources))
            return;
        const operation = openGeneration + 1, loaded = contentState();
        await open(true);
        if (operation === openGeneration && contentState() === loaded)
            markClean();
        toast(t('shell.opened', { name: item.title }));
    };
    const revert = async () => {
        const previous = lastOpened;
        if (!previous)
            throw Error('There is no opened version to return to yet.');
        if (!await confirmReplace(false))
            return;
        if (!await loadSources(previous.sources, previous.assets))
            return;
        const operation = openGeneration + 1, loaded = contentState();
        await open(true);
        if (operation === openGeneration && contentState() === loaded)
            markClean();
        toast(t('shell.reverted'));
    };
    // ----- Import a stylesheet: adds the CSS file and a file-level style declaration -----
    const importStylesheet = () => {
        const picker = doc.createElement('input');
        picker.type = 'file';
        picker.accept = '.css,text/css';
        picker.addEventListener('change', () => void (async () => {
            const file = picker.files?.[0];
            if (!file)
                return;
            if (editorDirty)
                throw Error('Apply or reload the source text before importing a stylesheet.');
            const name = normalizeLocation(file.name), text = await file.text();
            const root = files.get(documentEntry);
            if (!root)
                throw Error('The document has no root file.');
            files.set(name, { id: name, text, revision: String(++sequence), encoding: 'utf-8', writable: true });
            assets.set(name, file);
            const declaration = `style ${JSON.stringify(name)}\n`;
            if (!root.text.split('\n').some(line => line.trim() === declaration.trim())) {
                const updated = declaration + root.text;
                files.set(documentEntry, { ...root, text: updated, revision: String(++sequence) });
                if (entry === documentEntry)
                    editor.value = updated;
            }
            editGeneration++;
            editorDirty = false;
            pendingDocument = true;
            refreshFiles();
            await open(true);
            setDirty(true);
            scheduleDraft();
            toast(t('shell.stylesheet.imported', { name }));
        })().catch(showError));
        picker.click();
    };
    // ----- Print the current view (or the chosen capture scope) through the browser -----
    const printCurrent = async () => {
        if (!viewer)
            throw Error('Open a document first');
        const result = await viewer.capture({ scope: captureTarget(), format: 'svg', extent: 'content', includePreview: false, partial: 'label', stale: 'label' });
        if (!result.ok)
            throw Error(result.diagnostics.map(d => d.message).join('; ') || result.reason);
        const svgText = await result.artifacts[0].blob.text();
        const frame = doc.createElement('iframe');
        frame.setAttribute('aria-hidden', 'true');
        frame.tabIndex = -1;
        frame.style.cssText = 'position:fixed;right:0;bottom:0;width:0;height:0;border:0;visibility:hidden';
        doc.body.append(frame);
        const printDoc = frame.contentDocument;
        printDoc.open();
        printDoc.write('<!doctype html><html lang="en"><head><meta charset="utf-8"><title></title><style>@page{margin:12mm}html,body{margin:0}svg{display:block;width:100%;height:auto;max-height:calc(100vh - 2px)}</style></head><body></body></html>');
        printDoc.close();
        printDoc.title = doc.title;
        const parsed = new DOMParser().parseFromString(svgText, 'image/svg+xml').documentElement;
        printDoc.body.append(printDoc.importNode(parsed, true));
        const win = frame.contentWindow;
        win.addEventListener('afterprint', () => setTimeout(() => frame.remove(), 0));
        setTimeout(() => frame.remove(), 120000);
        win.focus();
        win.print();
    };
    // ----- Capture scope: what File › Export and Print include -----
    const chooseCaptureScope = () => {
        const chosen = standaloneDocument() && captureScope === 'workarea' ? 'view' : captureScope;
        const dialog = createStandardDialog(doc.body, { title: t('shell.capture.title'), modal: false });
        const note = doc.createElement('p');
        note.textContent = t('shell.capture.note');
        dialog.body.append(note);
        const choice = choiceField(dialog.body, t('shell.capture.title'), [
            { value: 'view', label: t('shell.capture.view'), preview: () => uiIcon(doc, 'fit-view') },
            ...(!standaloneDocument() ? [{ value: 'workarea', label: t('shell.capture.workarea'), description: t('shell.capture.workarea.description'), preview: () => uiIcon(doc, 'fit') }] : []),
            { value: 'selection', label: t('shell.capture.selection'), description: t('shell.capture.selection.description'), preview: () => uiIcon(doc, 'select') },
        ], chosen);
        choice.addEventListener('change', () => { captureScope = choice.value; toast(t('shell.capture.updated')); });
    };
    // ----- Help -----
    const siteLink = (path) => doc.querySelector('.app-site-nav') ? new URL('../' + path, doc.defaultView.location.href).href : undefined;
    const help = (label, path, shortcut) => ({ label, ...(shortcut ? { shortcut } : {}), hint: t('shell.hint.website'), enabled: () => !!siteLink(path), run: () => { const url = siteLink(path); if (url)
            doc.defaultView.open(url, '_blank', 'noopener'); } });
    const openHelp = () => { const url = siteLink('guide/index.html'); if (url)
        doc.defaultView.open(url, '_blank', 'noopener');
    else
        showShortcuts(); };
    const showAbout = () => {
        const dialog = createStandardDialog(doc.body, { title: t('shell.about.title') });
        const lines = [
            t('shell.about.tool', { tool: '@' + titleKey, edition: factories.edition === 'complete' ? '@shell.about.edition.complete' : '@shell.about.edition.native' }),
            t('shell.about.local'),
            t('shell.about.licence'),
            ...(languageInfo(currentLocale())?.draft ? [t('shell.about.draftLanguage', { name: languageInfo(currentLocale()).name })] : []),
        ];
        for (const text of lines) {
            const p = doc.createElement('p');
            p.textContent = text;
            dialog.body.append(p);
        }
        const link = doc.createElement('a');
        link.href = 'https://scratchbird.ca';
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = 'scratchbird.ca';
        dialog.body.append(link);
    };
    const applyViewSettings = (redraw = true) => {
        viewer?.setReaderTheme(readerTheme());
        if (isDesigner)
            surface.dataset.sbnMenus = '';
        surface.dataset.sbnGrid = viewPrefs.grid ? 'on' : 'off';
        surface.dataset.sbnSnap = viewPrefs.snap ? 'on' : 'off';
        surface.dataset.sbnLod = viewPrefs.lod ?? 'auto';
        surface.dataset.sbnWheel = viewPrefs.wheel ?? (isDesigner ? 'pan' : 'zoom');
        if (viewPrefs.quick === false)
            surface.dataset.sbnQuick = 'hidden';
        else
            delete surface.dataset.sbnQuick;
        const navigator = drawerFor(surface.querySelector('.sbn-viewer'), 'navigator');
        if (navigator) {
            if (viewPrefs.outline === false && navigator.mode !== 'hidden')
                navigator.setMode('hidden');
            else if (viewPrefs.outline !== false && navigator.mode === 'hidden')
                navigator.setMode('docked');
        }
        if (viewPrefs.outline === false && !detachedPanels.has('navigator'))
            surface.dataset.sbnOutline = 'hidden';
        else if (!detachedPanels.has('navigator'))
            delete surface.dataset.sbnOutline;
        doc.body.dataset.sbnStatus = viewPrefs.status === false ? 'hidden' : 'shown';
        const still = !!viewPrefs.motion || displayApplied.reduceMotion;
        if (still)
            doc.body.dataset.sbnMotion = 'reduced';
        else
            delete doc.body.dataset.sbnMotion;
        // Connector motion and SBNA playback (SMIL) are paused, not only CSS transitions.
        for (const stage of doc.querySelectorAll('.sbn-viewer-stage>svg')) {
            if (still) {
                stage.pauseAnimations();
                stage.setCurrentTime(0);
            }
            else
                stage.unpauseAnimations();
        }
        if (redraw)
            runCommand('view.redraw');
    };
    const toggleSetting = (key) => { viewPrefs[key] = !viewPrefs[key]; saveViewPrefs(); applyViewSettings(); };
    const showSetting = (key) => { viewPrefs[key] = viewPrefs[key] === false; saveViewPrefs(); applyViewSettings(false); };
    const setting = (label, checked, change, shortcut) => ({ label, checked, run: change, ...(shortcut ? { shortcut } : {}) });
    const choice = (label, current, value, change) => ({ label, radio: true, checked: () => current() === value, run: () => change(value) });
    const toggleFullScreen = () => { if (doc.fullscreenElement)
        void doc.exitFullscreen();
    else
        void doc.documentElement.requestFullscreen?.().catch(() => toast(t('shell.fullscreen.unavailable'), 'error')); };
    const viewerContainer = () => surface.querySelector('.sbn-viewer');
    const dockedIn = (selector, attribute) => ({
        element: () => surface.querySelector(selector),
        detaching: () => viewerContainer()?.removeAttribute(attribute),
        returned: () => { const container = viewerContainer(); if (container?.querySelector(selector))
            container.setAttribute(attribute, ''); },
    });
    const windowPanels = [
        { id: 'source', get title() { return t('shell.source.label'); }, element: () => panel, shown: () => main.dataset.sourceHidden !== 'true', show: () => showSource(false, true), hide: () => showSource(true, true),
            detaching: () => { main.dataset.sourceHidden = 'false'; main.dataset.sourceDetached = 'true'; }, returned: () => { delete main.dataset.sourceDetached; } },
        { id: 'inspector', get title() { return t('shell.panel.inspector'); }, hostClass: 'sbn-viewer', ...dockedIn('.sbn-designer-dock-right', 'data-sbn-dock-right'), shown: () => !!surface.querySelector('.sbn-designer-dock-right'), show: () => { const found = command('window.inspector'); if (commandEnabled(found))
                void found.run(true); }, hide: () => { command('window.inspector')?.run(false); }, available: () => commandEnabled(command('window.inspector')), get hint() { return t('shell.hint.select'); } },
        { id: 'palette', get title() { return t('shell.panel.palette'); }, hostClass: 'sbn-viewer', ...dockedIn('.sbn-designer-dock-left', 'data-sbn-dock-left'), shown: () => !!surface.querySelector('.sbn-designer-dock-left'), show: () => { const found = command('window.palette'); if (commandEnabled(found))
                void found.run(true); }, hide: () => { command('window.palette')?.run(false); }, available: () => commandEnabled(command('window.palette')), get hint() { return t('shell.hint.noPalette'); } },
        { id: 'navigator', get title() { return t('shell.panel.navigator'); }, hostClass: 'sbn-viewer', element: () => surface.querySelector('.sbn-viewer-outline'), shown: () => surface.dataset.sbnOutline !== 'hidden',
            show: () => { viewPrefs.outline = true; saveViewPrefs(); delete surface.dataset.sbnOutline; }, hide: () => { viewPrefs.outline = false; saveViewPrefs(); surface.dataset.sbnOutline = 'hidden'; },
            detaching: () => { surface.dataset.sbnOutline = 'hidden'; }, returned: () => { if (viewPrefs.outline !== false)
                delete surface.dataset.sbnOutline; }, available: () => !!viewer },
    ];
    const panelOf = (id) => windowPanels.find(item => item.id === id);
    const panelMode = (definition) => { const drawer = drawerFor(viewerContainer(), definition.id); if (drawer)
        return drawer.mode; const detached = detachedPanels.get(definition.id); return detached ? 'floating' : definition.shown() ? 'docked' : 'hidden'; };
    function setPanelMode(definition, mode) {
        if (definition.id !== 'source') {
            if (!drawerFor(viewerContainer(), definition.id) && mode !== 'hidden')
                definition.show();
            const drawer = drawerFor(viewerContainer(), definition.id);
            if (drawer) {
                drawer.setMode(mode);
                refreshMenus();
                return;
            }
        }
        detachedPanels.get(definition.id)?.dock();
        if (mode === 'hidden') {
            definition.hide();
            refreshMenus();
            return;
        }
        if (!definition.shown())
            definition.show();
        const element = definition.element();
        if (mode === 'docked' || !element) {
            refreshMenus();
            return;
        }
        definition.detaching?.();
        const options = { title: definition.title, name: definition.id, hostClass: definition.hostClass ?? '', onKeydown: globalKeydown, onReturn: () => { detachedPanels.delete(definition.id); definition.returned?.(); refreshSourcePanelControls(); refreshMenus(); } };
        const result = floatPanel(element, { ...options, actions: [{ label: t('shell.panel.dock'), title: t('shell.panel.dock.title'), run: () => setPanelMode(definition, 'docked') }] });
        detachedPanels.set(definition.id, result);
        refreshSourcePanelControls();
        refreshMenus();
    }
    const sourceModes = doc.createElement('div');
    sourceModes.className = 'sbn-drawer-controls';
    sourceModes.setAttribute('role', 'group');
    setLabel(sourceModes, 'shell.source.controls', 'aria-label');
    sourceHeading.insertBefore(sourceModes, collapseSource);
    const sourceModeButtons = new Map();
    for (const [mode, key, icon] of [['floating', 'shell.source.float', 'layers'], ['docked', 'shell.source.dock', 'fit']]) {
        const button = doc.createElement('button');
        button.type = 'button';
        setLabel(button, key, 'aria-label');
        setLabel(button, key + '.title', 'title');
        button.append(uiIcon(doc, icon));
        button.addEventListener('click', () => setPanelMode(panelOf('source'), mode));
        sourceModes.append(button);
        sourceModeButtons.set(mode, button);
    }
    function refreshSourcePanelControls() { for (const [mode, button] of sourceModeButtons)
        button.hidden = mode === panelMode(panelOf('source')); }
    refreshSourcePanelControls();
    surface.addEventListener('sbn:drawer-change', event => {
        const detail = event.detail;
        if (!detail?.drawer || event.target !== viewerContainer())
            return;
        const { id, drawer } = detail;
        if (drawer.detached)
            detachedPanels.set(id, drawer.detached);
        else
            detachedPanels.delete(id);
        if (id === 'navigator') {
            viewPrefs.outline = drawer.mode !== 'hidden';
            saveViewPrefs();
            if (drawer.mode === 'docked')
                delete surface.dataset.sbnOutline;
            else
                surface.dataset.sbnOutline = 'hidden';
        }
        refreshMenus();
    });
    const togglePanel = (id) => { const definition = panelOf(id); if (panelMode(definition) === 'hidden') {
        if (!definition.available || definition.available())
            setPanelMode(definition, 'docked');
    }
    else
        setPanelMode(definition, 'hidden'); };
    const panelMenu = (id, shortcut) => {
        const definition = panelOf(id), usable = () => panelMode(definition) !== 'hidden' || !definition.available || definition.available();
        const mode = (label, value) => ({ label, radio: true, checked: () => panelMode(definition) === value, enabled: usable, ...(definition.hint ? { hint: definition.hint } : {}), run: () => setPanelMode(definition, value) });
        return { kind: 'submenu', label: definition.title, items: () => [mode(t('shell.panel.docked'), 'docked'), mode(t('shell.panel.floating'), 'floating'), { ...mode(t('shell.panel.hidden'), 'hidden'), ...(shortcut ? { shortcut } : {}) }] };
    };
    const toggleSource = () => { const definition = panelOf('source'), current = panelMode(definition); setPanelMode(definition, current === 'hidden' ? 'docked' : current === 'docked' ? 'hidden' : 'docked'); };
    const runFind = () => { if (panelMode(panelOf('navigator')) === 'hidden')
        setPanelMode(panelOf('navigator'), 'docked'); return runCommand('edit.find'); };
    // ----- The menus -----
    const zoomPresets = [25, 50, 75, 100, 150, 200, 400];
    const recentItems = () => { const list = readRecent(); return list.length ? list.map(item => ({ label: item.title, run: () => openRecent(item) })) : [{ label: t('shell.menu.noRecent'), enabled: () => false }]; };
    // Top-level names are getters so the bar can relabel them when the language changes (see `refresh` in menus.ts).
    const menuSpecs = [
        { get label() { return t('shell.menu.file'); }, items: () => isVerifier ? [
                { label: t('shell.menu.openFiles'), shortcut: 'Ctrl+O', run: openFiles }, { label: t('shell.menu.openSample'), run: openSampleDialog }, separator,
                heading(t('shell.menu.report')), { label: t('shell.menu.downloadReport'), run: downloadSource }, separator, { label: t('shell.menu.shortcuts'), shortcut: '?', run: showShortcuts },
            ] : [
                ...(isDesigner ? [{ label: t('shell.menu.newDiagram'), shortcut: 'Ctrl+Alt+N', run: newDocument }] : []),
                { label: t('shell.menu.openFiles'), shortcut: 'Ctrl+O', run: openFiles }, { label: t('shell.menu.openSample'), run: openSampleDialog },
                ...(isDesigner ? [{ kind: 'submenu', label: t('shell.menu.openRecent'), items: recentItems }] : []),
                separator, heading(t('shell.menu.save')),
                { label: t('shell.menu.downloadSbn'), shortcut: 'Ctrl+S', run: downloadSource },
                { label: t('shell.menu.saveBundle'), shortcut: 'Ctrl+Shift+S', run: saveBundle },
                { label: t('shell.menu.downloadAssets'), run: downloadAssets },
                ...(isDesigner ? [{ label: t('shell.menu.revert'), enabled: () => !!lastOpened, hint: t('shell.hint.nothingOpened'), run: revert }] : []),
                separator, heading(t('shell.menu.import')),
                ...(factories.fromMermaid ? [{ label: t('shell.menu.fromMermaid'), run: importMermaid }] : []),
                needsDesigner(bus(t('shell.menu.csvDataset'), 'workarea.import-csv')), needsDesigner({ label: t('shell.menu.cssStylesheet'), run: importStylesheet, enabled: () => !!viewer }),
                separator, heading(t('shell.menu.export')),
                { label: t('shell.menu.exportSvg'), run: exportAs('svg') }, { label: t('shell.menu.exportPng'), run: exportAs('png') }, { label: t('shell.menu.exportJson'), run: exportAs('json') }, { label: t('shell.menu.exportMarkdown'), run: exportAs('markdown') }, { label: t('shell.menu.exportCsv'), run: exportAs('csv') },
                { label: t('shell.menu.print'), shortcut: 'Ctrl+P', run: printCurrent, enabled: () => !!viewer },
            ] },
        { get label() { return t('shell.menu.edit'); }, items: () => [
                bus(t('shell.menu.undo'), 'edit.undo', { shortcut: 'Ctrl+Z' }), bus(t('shell.menu.redo'), 'edit.redo', { shortcut: 'Ctrl+Shift+Z' }), separator,
                bus(t('shell.menu.cut'), 'edit.cut', { shortcut: 'Ctrl+X', hint: t('shell.hint.select') }), bus(t('shell.menu.copy'), 'edit.copy', { shortcut: 'Ctrl+C', hint: t('shell.hint.select') }),
                bus(t('shell.menu.paste'), 'edit.paste', { shortcut: 'Ctrl+V' }), bus(t('shell.menu.pasteInPlace'), 'edit.paste-in-place', { shortcut: 'Ctrl+Shift+V' }), bus(t('shell.menu.pasteReference'), 'edit.paste-reference', { shortcut: 'Ctrl+Alt+V' }),
                bus(t('shell.menu.duplicate'), 'edit.duplicate', { shortcut: 'Ctrl+D', hint: t('shell.hint.select') }), bus(t('shell.menu.delete'), 'edit.delete', { shortcut: 'Delete', hint: t('shell.hint.select') }), separator,
                later(t('shell.menu.selectAll'), 'Ctrl+A'), later(t('shell.menu.selectConnected')), bus(t('shell.menu.deselect'), 'edit.deselect', { shortcut: 'Esc' }), separator,
                { label: t('shell.menu.find'), shortcut: 'Ctrl+F', enabled: () => commandEnabled(command('edit.find')), run: () => { runFind(); } },
                bus(t('shell.menu.rename'), 'edit.rename', { shortcut: 'F2', hint: t('shell.hint.select') }), bus(t('shell.menu.properties'), 'edit.properties', { shortcut: 'P', hint: t('shell.hint.select') }),
                bus(t('shell.menu.appearance'), 'edit.appearance', { hint: t('shell.hint.select') }), bus(t('shell.menu.reviewStatus'), 'edit.status', { hint: t('shell.hint.select') }),
            ] },
        { get label() { return t('shell.menu.workarea'); }, items: () => documentItems([
                bus(t('shell.menu.workareaSettings'), 'workarea.settings', { hint: t('shell.hint.openDesigner') }), separator, heading(t('shell.menu.viewsAndElements')),
                bus(t('shell.menu.addView'), 'workarea.add-view'), { label: t('shell.menu.addDocumentView'), enabled: () => commandEnabled(command('document.new')), hint: t('shell.hint.openDesigner'), run: () => { runCommand('document.new'); } },
                later(t('shell.menu.placeExisting')), bus(t('shell.menu.addElement'), 'workarea.add-element', { shortcut: 'A' }), bus(t('shell.menu.addExisting'), 'workarea.add-existing'), bus(t('shell.menu.connect'), 'workarea.connect', { shortcut: 'C' }), bus(t('shell.menu.addEntity'), 'workarea.add-entity', { hint: t('shell.hint.erd') }),
                bus(t('shell.menu.reflow'), 'workarea.reflow', { hint: t('shell.hint.reflow') }),
                { label: t('shell.panel.navigator'), shortcut: 'Ctrl+Shift+E', checked: () => panelMode(panelOf('navigator')) !== 'hidden', run: () => togglePanel('navigator') },
                later(t('shell.menu.layers')), later(t('shell.menu.regions')), later(t('shell.menu.bookmarks')), separator, heading(t('shell.menu.data')),
                bus(t('shell.menu.datasets'), 'workarea.datasets'), bus(t('shell.menu.importCsv'), 'workarea.import-csv'), bus(t('shell.menu.projection'), 'workarea.projection', { hint: t('shell.hint.dataBound') }),
                separator, heading(t('shell.menu.styles')), later(t('shell.menu.workareaDefaults')), needsDesigner({ label: t('shell.menu.importStylesheet'), run: importStylesheet, enabled: () => !!viewer }),
            ]).map(needsDesigner) },
        { get label() { return t('shell.menu.view'); }, items: () => documentItems([
                bus(t('shell.menu.zoomIn'), 'view.zoom-in', { shortcut: 'Ctrl+=' }), bus(t('shell.menu.zoomOut'), 'view.zoom-out', { shortcut: 'Ctrl+−' }),
                { kind: 'submenu', label: t('shell.menu.zoomTo'), enabled: () => commandEnabled(command('view.zoom')), items: () => zoomPresets.map(percent => bus(t('shell.zoom.percent', { percent }), 'view.zoom', { argument: percent, checked: () => command('view.zoom')?.value?.() === percent + '%', radio: true })) },
                bus(t('shell.menu.actualSize'), 'view.actual-size', { shortcut: 'Ctrl+0' }), separator,
                bus(t('shell.menu.fitWorkarea'), 'view.fit-workarea', { shortcut: 'Shift+1' }), bus(t('shell.menu.fitSelection'), 'view.fit-selection', { shortcut: 'Shift+2' }), bus(t('shell.menu.fitView'), 'view.fit-view', { shortcut: 'Shift+3' }),
                bus(t('shell.menu.expandView'), 'view.expand', { checked: () => !!command('view.expand')?.checked?.() }), bus(t('shell.menu.back'), 'view.back', { shortcut: 'Alt+←' }), bus(t('shell.menu.forward'), 'view.forward', { shortcut: 'Alt+→' }),
                bus(t('shell.menu.itemDetails'), 'view.details'), separator,
                setting(t('shell.menu.showGrid'), () => !!viewPrefs.grid, () => toggleSetting('grid')), setting(t('shell.menu.snapToGrid'), () => !!viewPrefs.snap, () => toggleSetting('snap')),
                later(t('shell.menu.rulers')), later(t('shell.menu.guides')),
                { kind: 'submenu', label: t('shell.menu.miniViews'), items: () => [choice(t('shell.menu.miniViews.auto'), () => viewPrefs.lod ?? 'auto', 'auto', value => { viewPrefs.lod = value; saveViewPrefs(); applyViewSettings(); }), choice(t('shell.menu.miniViews.frames'), () => viewPrefs.lod ?? 'auto', 'frames', value => { viewPrefs.lod = value; saveViewPrefs(); applyViewSettings(); }), choice(t('shell.menu.miniViews.never'), () => viewPrefs.lod ?? 'auto', 'full', value => { viewPrefs.lod = value; saveViewPrefs(); applyViewSettings(); })] },
                { kind: 'submenu', label: t('shell.menu.mouseWheel'), items: () => [choice(t('shell.menu.wheel.scrolls'), () => surface.dataset.sbnWheel ?? 'zoom', 'pan', value => { viewPrefs.wheel = value; saveViewPrefs(); applyViewSettings(false); }), choice(t('shell.menu.wheel.zooms'), () => surface.dataset.sbnWheel ?? 'zoom', 'zoom', value => { viewPrefs.wheel = value; saveViewPrefs(); applyViewSettings(false); })] },
                later(t('shell.menu.printSize')), separator,
                ...(isDesigner ? [setting(t('shell.menu.quickToolbar'), () => viewPrefs.quick !== false, () => showSetting('quick'))] : []),
                setting(t('shell.menu.statusBar'), () => viewPrefs.status !== false, () => showSetting('status')),
                setting(t('shell.menu.reducedMotion'), () => !!viewPrefs.motion, () => toggleSetting('motion')), { label: t('shell.menu.display'), run: displayDialog },
                // Each language is listed in its own name. The pseudo-locales (for testing) show only while one is in use.
                { kind: 'submenu', label: t('shell.menu.language'), items: () => availableLocales().filter(locale => !PSEUDO_LOCALES.includes(locale) || PSEUDO_LOCALES.includes(currentLocale())).map(locale => choice(languageName(locale), currentLocale, locale, chooseLanguage)) },
                { label: t('shell.menu.fullScreen'), shortcut: 'F11', run: toggleFullScreen, checked: () => !!doc.fullscreenElement },
            ]) },
        { get label() { return t('shell.menu.document'); }, items: () => documentItems([
                bus(t('shell.menu.newDocumentView'), 'document.new', { hint: t('shell.hint.openDesigner') }), separator,
                bus(t('shell.menu.pageSetup'), 'document.page-setup'), bus(t('shell.menu.header'), 'document.header'), bus(t('shell.menu.footer'), 'document.footer'),
                { label: t('shell.menu.captureScope'), run: chooseCaptureScope, enabled: () => !!viewer }, later(t('shell.menu.pagePreview')), later(t('shell.menu.documentDefaults')), separator,
                bus(t('shell.menu.exportDocument'), 'document.export', { shortcut: 'Ctrl+E' }), { label: t('shell.menu.print'), shortcut: 'Ctrl+P', run: printCurrent, enabled: () => !!viewer },
            ]).map(needsDesigner) },
        { get label() { return t('shell.menu.window'); }, items: () => [
                panelMenu('source', 'Ctrl+\\'), panelMenu('inspector', 'Ctrl+I'), panelMenu('palette'), panelMenu('navigator', 'Ctrl+Shift+E'), separator,
                heading(t('shell.menu.openWindows')),
                ...(detachedPanels.size ? [...detachedPanels].map(([id, detached]) => ({ label: t('shell.window.floating', { name: panelOf(id).title }), run: () => detached.focus() })) : [{ label: t('shell.menu.noDetached'), enabled: () => false }]),
                separator, { label: t('shell.menu.dockAll'), enabled: () => detachedPanels.size > 0, run: () => { for (const detached of [...detachedPanels.values()])
                        detached.dock(); } },
                { label: t('shell.menu.resetLayout'), run: () => { for (const detached of [...detachedPanels.values()])
                        detached.dock(); try {
                        for (const key of Object.keys(localStorage))
                            if (key.startsWith('sbn.detached.'))
                                localStorage.removeItem(key);
                    }
                    catch { /* optional */ } delete viewPrefs.sourceWidth; viewPrefs.sourceHidden = false; viewPrefs.outline = true; saveViewPrefs(); setSourceWidth(340, false); showSource(false); applyViewSettings(); toast(t('shell.layout.reset')); } },
            ] },
        { get label() { return t('shell.menu.help'); }, items: () => [
                { label: t('shell.menu.shortcuts'), shortcut: '?', run: showShortcuts }, separator,
                help(t('shell.menu.guide'), 'guide/index.html', 'F1'), help(t('shell.menu.languageReference'), 'reference/index.html'), help(t('shell.menu.fieldGuide'), 'field-guide/index.html'), help(t('shell.menu.gallery'), 'gallery/index.html'), separator,
                { label: t('shell.menu.about'), run: showAbout },
            ] },
    ];
    // The bar's own name is read again by `refresh`, so it follows the language.
    const menuBar = createMenuBar(doc, menuSpecs, { get label() { return t(isDesigner ? 'shell.menubar.designer' : isVerifier ? 'shell.menubar.verifier' : 'shell.menubar.viewer'); }, onError: showError });
    bar.insertBefore(menuBar.element, siteSlot);
    let menuFrame = 0;
    onLocaleChange(() => { syncDocument(); relabel(doc.body); menuBar.refresh(); if (statusKey && !status.classList.contains('app-error'))
        statusText.textContent = t(statusKey); });
    refreshMenus = () => { if (menuFrame || !menuBar.isOpen())
        return; menuFrame = requestAnimationFrame(() => { menuFrame = 0; menuBar.refresh(); }); };
    // ----- Status bar zoom control -----
    const zoomGroup = doc.createElement('div');
    zoomGroup.className = 'app-zoom';
    zoomGroup.setAttribute('role', 'group');
    setLabel(zoomGroup, 'shell.zoom.group', 'aria-label');
    zoomGroup.hidden = true;
    const zoomButton = (text, labelKey, titleKey, run, titleParams) => { const button = doc.createElement('button'); button.type = 'button'; button.textContent = text; setLabel(button, labelKey, 'aria-label'); setLabel(button, titleKey, 'title', titleParams); button.addEventListener('click', run); zoomGroup.append(button); return button; };
    const zoomOutButton = zoomButton('−', 'shell.menu.zoomOut', 'shell.zoom.out.title', () => { runCommand('view.zoom-out'); }, { shortcut: 'Ctrl+−' });
    const zoomValue = zoomButton('100%', 'shell.zoom.level', 'shell.zoom.level.title', () => openPopupMenu(zoomValue, documentItems([
        ...zoomPresets.map(percent => ({ label: t('shell.zoom.percent', { percent }), radio: true, checked: () => command('view.zoom')?.value?.() === percent + '%', run: () => { runCommand('view.zoom', percent); } })),
        separator, { label: t('shell.menu.fitWorkarea'), shortcut: 'Shift+1', run: () => { runCommand('view.fit-workarea'); } }, { label: t('shell.menu.fitSelection'), shortcut: 'Shift+2', enabled: () => commandEnabled(command('view.fit-selection')), run: () => { runCommand('view.fit-selection'); } }, { label: t('shell.menu.fitView'), shortcut: 'Shift+3', enabled: () => commandEnabled(command('view.fit-view')), run: () => { runCommand('view.fit-view'); } },
        separator, { label: t('shell.zoom.custom'), run: customZoom },
    ]), t('shell.zoom.level'), showError));
    zoomValue.className = 'app-zoom-value';
    zoomValue.setAttribute('aria-haspopup', 'menu');
    zoomValue.setAttribute('aria-expanded', 'false');
    const zoomInButton = zoomButton('+', 'shell.menu.zoomIn', 'shell.zoom.in.title', () => { runCommand('view.zoom-in'); }, { shortcut: 'Ctrl+=' });
    // View > Display: theme, display profile, text size and focus ring, applied live and kept on this device.
    displayChanged = () => applyViewSettings();
    function displayDialog() {
        const dialog = createStandardDialog(doc.body, { title: t('shell.display.title'), modal: false });
        const themeLabels = { system: t('shell.display.system'), light: t('shell.display.light'), dark: t('shell.display.dark'), midnight: t('shell.display.midnight'), warm: t('shell.display.warm'), forest: t('shell.display.forest'), graphite: t('shell.display.graphite'), 'contrast-light': t('shell.display.contrastLight'), 'contrast-dark': t('shell.display.contrastDark') };
        const profileLabels = { system: t('shell.display.system'), standard: t('shell.display.standard'), comfortable: t('shell.display.comfortable'), 'contrast-light': t('shell.display.contrastLight'), 'contrast-dark': t('shell.display.contrastDark'), 'low-vision': t('shell.display.lowVision'), 'large-targets': t('shell.display.largeTargets'), 'reduced-motion': t('shell.display.reducedMotion'), compact: t('shell.display.compact') };
        const select = (label, options, value, change) => {
            const wrapper = doc.createElement('label');
            wrapper.textContent = label;
            const control = doc.createElement('select');
            for (const [key, text] of Object.entries(options)) {
                const option = doc.createElement('option');
                option.value = key;
                option.textContent = text;
                control.append(option);
            }
            control.value = value;
            control.addEventListener('change', () => change(control.value));
            wrapper.append(control);
            dialog.body.append(wrapper);
            return control;
        };
        const apply = () => { saveDisplay(); applyDisplay(); applyViewSettings(); };
        const theme = select(t('shell.display.colours'), themeLabels, display.theme ?? 'system', value => { display.theme = value; shareTheme(display.theme); apply(); });
        const profile = select(t('shell.display.profile'), Object.fromEntries(UI_PRESENTATION_NAMES.map(name => [name, profileLabels[name]])), display.presentation ?? 'system', value => { display.presentation = value; theme.disabled = value.startsWith('contrast-'); apply(); });
        theme.disabled = profile.value.startsWith('contrast-');
        const note = doc.createElement('p');
        note.textContent = t('shell.display.note');
        dialog.body.append(note);
        const size = numberField(dialog.body, t('shell.display.textSize'), display.textScale ?? 100, { min: 75, max: 300, step: 5 });
        size.addEventListener('input', () => { if (!size.checkValidity()) {
            dialog.showError(t('shell.display.textSize.error'));
            return;
        } dialog.showError(''); display.textScale = size.valueAsNumber; apply(); });
        const focus = numberField(dialog.body, t('shell.display.focusRing'), display.focusWidth ?? 2, { min: 2, max: 8 });
        focus.addEventListener('input', () => { if (!focus.checkValidity()) {
            dialog.showError(t('shell.display.focusRing.error'));
            return;
        } dialog.showError(''); display.focusWidth = focus.valueAsNumber; apply(); });
        const reset = doc.createElement('button');
        reset.type = 'button';
        reset.textContent = t('shell.display.reset');
        reset.addEventListener('click', () => { for (const key of Object.keys(display))
            delete display[key]; theme.value = profile.value = 'system'; theme.disabled = false; size.value = '100'; focus.value = '2'; syncNumberField(size); syncNumberField(focus); apply(); });
        dialog.footer.prepend(reset);
    }
    function customZoom() {
        const original = parseInt(command('view.zoom')?.value?.() ?? '100', 10);
        const dialog = createStandardDialog(doc.body, { title: t('shell.zoom.level'), modal: false });
        const field = numberField(dialog.body, t('shell.zoom.field'), original, { min: 5, max: 3200 });
        field.addEventListener('input', () => { if (!field.checkValidity() || !Number.isFinite(field.valueAsNumber)) {
            dialog.showError(t('shell.zoom.error'));
            return;
        } dialog.showError(''); runCommand('view.zoom', field.valueAsNumber); });
    }
    status.append(zoomGroup);
    const updateStatusZoom = () => {
        const zoom = command('view.zoom');
        zoomGroup.hidden = !zoom;
        if (!zoom)
            return;
        zoomValue.textContent = zoom.value?.() ?? '—';
        const enabled = commandEnabled(zoom);
        zoomOutButton.disabled = zoomInButton.disabled = zoomValue.disabled = !enabled;
    };
    surface.addEventListener(UI_COMMANDS_CHANGED, () => { updateStatusZoom(); refreshMenus(); });
    // The tools row only holds file/view pickers now; hide it when it would be empty.
    const updateToolsRow = () => { tools.dataset.empty = String(![...tools.children].some(child => child instanceof HTMLElement && !child.hidden && child.tagName !== 'INPUT' && !child.classList.contains('app-spacer') && getComputedStyle(child).display !== 'none')); };
    new MutationObserver(updateToolsRow).observe(tools, { subtree: true, attributes: true, attributeFilter: ['hidden'], childList: true });
    updateToolsRow();
    // ----- Keyboard shortcuts (also forwarded from detached panels) -----
    function globalKeydown(event) {
        if (event.defaultPrevented)
            return;
        const target = event.target;
        const within = (selector) => !!target && typeof target.closest === 'function' && !!target.closest(selector);
        const typing = !!target?.isContentEditable || within('input, textarea, select, [contenteditable=true]');
        const inDiagram = within('.sbn-viewer') && target.ownerDocument === doc, inDialog = within('.sbn-ui-dialog');
        const mod = event.ctrlKey || event.metaKey, letter = event.code.startsWith('Key') ? event.code.slice(3).toLowerCase() : event.key.toLowerCase();
        const take = (done) => { if (done)
            event.preventDefault(); };
        if (mod && !event.altKey && letter === 's') {
            event.preventDefault();
            void (event.shiftKey ? saveBundle() : downloadSource()).catch(showError);
            return;
        }
        if (mod && !event.altKey && !event.shiftKey && letter === 'o') {
            event.preventDefault();
            void openFiles().catch(showError);
            return;
        }
        if (mod && event.key === '\\') {
            event.preventDefault();
            toggleSource();
            return;
        }
        if (event.key === 'F1') {
            event.preventDefault();
            openHelp();
            return;
        }
        if (mod && event.altKey && letter === 'n' && isDesigner) {
            event.preventDefault();
            void newDocument().catch(showError);
            return;
        }
        if (typing || inDialog || menuBar.isOpen())
            return;
        if (event.key === '?' && !mod && !doc.querySelector('.sbn-ui-dialog')) {
            event.preventDefault();
            showShortcuts();
            return;
        }
        if (mod && event.shiftKey && !event.altKey && letter === 'e') {
            event.preventDefault();
            togglePanel('navigator');
            return;
        }
        if (mod && !event.shiftKey && !event.altKey && letter === 'i') {
            if (isDesigner) {
                event.preventDefault();
                togglePanel('inspector');
            }
            return;
        }
        if (mod && !event.shiftKey && !event.altKey && letter === 'e') {
            take(runCommand('document.export'));
            return;
        }
        if (mod && !event.shiftKey && !event.altKey && letter === 'p') {
            event.preventDefault();
            void printCurrent().catch(showError);
            return;
        }
        if (mod && !event.shiftKey && !event.altKey && letter === 'f') {
            take(runFind());
            return;
        }
        if (mod && !event.altKey && (event.key === '=' || event.key === '+')) {
            take(runCommand('view.zoom-in'));
            return;
        }
        if (mod && !event.altKey && (event.key === '-' || event.key === '_')) {
            take(runCommand('view.zoom-out'));
            return;
        }
        if (mod && !event.altKey && event.key === '0') {
            take(runCommand('view.actual-size'));
            return;
        }
        if (event.altKey && !mod && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
            take(runCommand(event.key === 'ArrowLeft' ? 'view.back' : 'view.forward'));
            return;
        }
        if (event.shiftKey && !mod && !event.altKey && ['Digit1', 'Digit2', 'Digit3'].includes(event.code)) {
            take(runCommand(event.code === 'Digit1' ? 'view.fit-workarea' : event.code === 'Digit2' ? 'view.fit-selection' : 'view.fit-view'));
            return;
        }
        if (!isDesigner)
            return;
        if (mod && !event.altKey && !event.shiftKey && letter === 'x') {
            take(runCommand('edit.cut'));
            return;
        }
        if (mod && !event.altKey && !event.shiftKey && letter === 'c') {
            take(runCommand('edit.copy'));
            return;
        }
        if (mod && event.altKey && letter === 'v') {
            take(runCommand('edit.paste-reference'));
            return;
        }
        if (mod && event.shiftKey && letter === 'v') {
            take(runCommand('edit.paste-in-place'));
            return;
        }
        if (mod && !event.altKey && letter === 'v') {
            take(runCommand('edit.paste'));
            return;
        }
        if (mod && !event.shiftKey && !event.altKey && letter === 'd') {
            take(runCommand('edit.duplicate'));
            return;
        }
        if (mod && !event.shiftKey && !event.altKey && letter === 'y') {
            take(runCommand('edit.redo'));
            return;
        }
        // Inside the diagram the designer handles undo and Delete itself.
        if (!inDiagram && mod && !event.altKey && letter === 'z') {
            take(runCommand(event.shiftKey ? 'edit.redo' : 'edit.undo'));
            return;
        }
    }
    doc.addEventListener('keydown', globalKeydown);
    applyViewSettings(false);
    surface.addEventListener('dragover', event => event.preventDefault());
    surface.addEventListener('drop', event => {
        event.preventDefault();
        if (event.dataTransfer?.files)
            void (async () => { const selected = Array.from(event.dataTransfer.files); if (await confirmReplace())
                await readFiles(selected); })().catch(showError);
    });
    // ----- Initial document: the website's example, a kept draft, or a blank document -----
    const draft = pendingRecovery;
    if (factories.initial) {
        entry = documentEntry = factories.initial.sources.entry;
        for (const file of factories.initial.sources.files)
            files.set(file.id, file);
        for (const [id, asset] of Object.entries(factories.initial.assets ?? {})) {
            assets.set(id, new File([asset.text], id, { type: asset.mime }));
            draftAssets.push(encodeDraftAsset(id, asset.mime, new TextEncoder().encode(asset.text)));
        }
        editor.value = files.get(entry)?.text ?? '';
    }
    else {
        editor.value = isDesigner ? BLANK_DOCUMENT : examples['ERD whiteboard'];
        files.set(entry, { id: entry, text: editor.value, revision: String(++sequence), encoding: 'utf-8', writable: true });
    }
    refreshFiles();
    markClean();
    void open().then(() => {
        factories.ready?.({ ...(viewer ? { viewer } : {}), ...(designer ? { designer } : {}), ...(verifier ? { verifier } : {}) });
        if (draft) {
            const banner = doc.createElement('div');
            recoveryBanner = banner;
            banner.className = 'app-banner';
            banner.setAttribute('role', 'region');
            setLabel(banner, 'shell.recovery.region', 'aria-label');
            const when = new Date(draft.savedAt);
            const text = doc.createElement('span');
            setLabel(text, 'shell.recovery.message', 'text', { when: Number.isNaN(when.getTime()) ? '@shell.recovery.earlier' : when.toLocaleString(), count: draft.files.length });
            const sp = doc.createElement('span');
            sp.className = 'app-spacer';
            const restore = doc.createElement('button');
            restore.type = 'button';
            setLabel(restore, 'shell.recovery.restore');
            restore.classList.add('app-primary');
            const discard = doc.createElement('button');
            discard.type = 'button';
            setLabel(discard, 'shell.recovery.discard');
            banner.append(text, sp, restore, discard);
            main.prepend(banner);
            restore.addEventListener('click', () => {
                void (async () => {
                    if (!await confirmReplace(false))
                        return;
                    if (!await loadSources(draft, restoreDraftAssets(draft)))
                        return;
                    const operation = openGeneration + 1;
                    try {
                        await open(true);
                    }
                    finally {
                        if (operation === openGeneration) {
                            setDirty(true);
                            persistDraft();
                        }
                    }
                    if (operation !== openGeneration)
                        return;
                    toast(t('shell.recovery.restored'));
                })().catch(showError);
            });
            discard.addEventListener('click', () => clearRecovery());
        }
    }).catch(showError);
}
//# sourceMappingURL=shell.js.map