import { contrastRatio as sharedContrastRatio } from '../../defaults/src/index.js';
/** Interface preferences only: these tokens never enter an SBN document. */
export const UI_THEME_NAMES = ['light', 'dark', 'midnight', 'warm', 'forest', 'graphite', 'contrast-light', 'contrast-dark'];
const colourTokens = ['bg', 'surface', 'input', 'text', 'muted', 'border', 'accent', 'accent-text', 'danger', 'shadow'];
const metrics = {
    'font-size': [13, 10, 40], 'control-height': [32, 24, 72], 'focus-width': [2, 2, 8],
    radius: [12, 0, 16], 'dialog-width': [480, 280, 560],
};
export const UI_THEME_TOKEN_NAMES = [...colourTokens, ...Object.keys(metrics)].map(name => `--sbn-ui-${name}`);
const themes = {
    light: ['#f3f6fc', '#ffffff', '#f8faff', '#18263d', '#55677f', '#d6dfed', '#3468db', '#ffffff', '#a71d3a', '#14243620'],
    dark: ['#0f172a', '#1b263b', '#111c30', '#f1f5fc', '#abbad0', '#35445e', '#80b3ff', '#10233d', '#ff9dad', '#02081780'],
    midnight: ['#070b16', '#11182b', '#0b1020', '#f1efff', '#b3b0cf', '#34344f', '#b4a2ff', '#1b1237', '#ff9dad', '#00000090'],
    warm: ['#f7f2e8', '#fffaf2', '#fdf8ef', '#44382d', '#79634c', '#dfd0ba', '#955023', '#ffffff', '#aa3140', '#49372120'],
    forest: ['#eef3ea', '#fbfdf9', '#f4f8f1', '#14261a', '#476052', '#c3d6c4', '#2f6b3a', '#ffffff', '#a8001c', '#14261a20'],
    graphite: ['#131517', '#1d2023', '#17191c', '#eceef0', '#aeb4bb', '#353a40', '#cdd3da', '#131517', '#ffb4b4', '#00000090'],
    // High contrast: every text, border, accent and danger colour is at least 7:1 against its surface (WCAG AAA).
    'contrast-light': ['#ffffff', '#ffffff', '#ffffff', '#000000', '#262626', '#000000', '#0a4fa8', '#ffffff', '#a8001c', '#000000a0'],
    'contrast-dark': ['#000000', '#0b0b0b', '#000000', '#ffffff', '#e8e8e8', '#ffffff', '#5fd4ff', '#000000', '#ff8a8a', '#ffffff40'],
};
const themeProperties = (name) => colourTokens.map((token, index) => `--sbn-ui-${token}:${themes[name][index]}`).join(';');
const css = `
:root{${themeProperties('light')};${Object.entries(metrics).map(([key, values]) => `--sbn-ui-${key}:${values[0]}px`).join(';')}}
${UI_THEME_NAMES.map(name => `[data-sbn-ui-theme="${name}"]{${themeProperties(name)};color-scheme:${name === 'dark' || name === 'midnight' || name === 'graphite' || name === 'contrast-dark' ? 'dark' : 'light'}}`).join('\n')}
.sbn-ui-layer{position:fixed;inset:0;display:grid;align-items:center;justify-items:center;padding:12px;box-sizing:border-box;pointer-events:auto;background:var(--sbn-ui-shadow);isolation:isolate}
.sbn-ui-layer[data-modal=false]{pointer-events:none;background:transparent}
.sbn-ui-layer[data-positioned]>.sbn-ui-dialog{position:absolute;width:min(var(--sbn-ui-dialog-width),calc(100% - 24px))}
.sbn-ui-dialog{position:relative;box-sizing:border-box;display:grid;grid-template-rows:auto minmax(0,1fr) auto auto;width:min(var(--sbn-ui-dialog-width),100%);max-height:min(640px,calc(100vh - 24px));max-height:min(640px,calc(100dvh - 24px));min-height:0;overflow:hidden;background:var(--sbn-ui-surface);color:var(--sbn-ui-text);border:1px solid var(--sbn-ui-border);border-radius:var(--sbn-ui-radius);box-shadow:0 22px 64px var(--sbn-ui-shadow),0 2px 10px var(--sbn-ui-shadow);font:var(--sbn-ui-font-size)/1.4 Inter,system-ui,sans-serif;pointer-events:auto}
.sbn-ui-dialog[data-sbn-resized]{max-width:calc(100vw - 24px);max-height:calc(100dvh - 24px)}
.sbn-ui-dialog *,.sbn-ui-colour-field *{box-sizing:border-box}
.sbn-ui-icon{display:inline-block;width:16px;height:16px;min-height:0;flex:none;pointer-events:none;vertical-align:middle}
.sbn-ui-dialog-header{display:flex;align-items:center;gap:8px;padding:6px 10px;border-bottom:1px solid var(--sbn-ui-border)}
.sbn-ui-dialog-header h3{flex:1;min-width:0;margin:0;font-size:14px;line-height:1.4;font-weight:650;letter-spacing:-.015em;overflow-wrap:anywhere}
.sbn-ui-dialog-body{min-height:0;overflow:auto;overscroll-behavior:contain;padding:10px 12px}
.sbn-ui-dialog-footer{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px;margin:0;padding:8px 34px 8px 12px;border-top:1px solid var(--sbn-ui-border);background:var(--sbn-ui-bg)}
.sbn-ui-dialog-error{color:var(--sbn-ui-danger);margin:0;padding:6px 12px;max-height:80px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.sbn-ui-dialog [hidden]{display:none!important}
.sbn-ui-dialog-error[hidden]{display:none}
.sbn-ui-dialog label{display:block;margin:6px 0}
.sbn-ui-dialog label>input,.sbn-ui-dialog label>select,.sbn-ui-dialog label>textarea{display:block;margin-top:3px}
.sbn-ui-dialog input:not([type=checkbox]):not([type=radio]),.sbn-ui-dialog select,.sbn-ui-dialog textarea,.sbn-ui-colour-field input{width:100%;min-width:0;min-height:var(--sbn-ui-control-height);padding:4px 7px;border:1px solid var(--sbn-ui-border);border-radius:8px;background:var(--sbn-ui-input);color:var(--sbn-ui-text);font:inherit}
.sbn-ui-dialog input[type=checkbox],.sbn-ui-dialog input[type=radio]{display:inline-block;width:auto;margin:0 6px 0 0;accent-color:var(--sbn-ui-accent)}
.sbn-ui-dialog textarea{min-height:88px;resize:vertical;white-space:pre-wrap}
.sbn-ui-dialog button,.sbn-ui-colour-field button{min-height:var(--sbn-ui-control-height);padding:4px 10px;border:1px solid var(--sbn-ui-border);border-radius:8px;background:var(--sbn-ui-input);color:var(--sbn-ui-text);font:inherit;cursor:pointer}
.sbn-ui-dialog button[data-sbn-apply]{background:var(--sbn-ui-accent);color:var(--sbn-ui-accent-text);border-color:var(--sbn-ui-accent)}
.sbn-ui-dialog button:not(:disabled):hover{border-color:var(--sbn-ui-accent)}
.sbn-ui-dialog button:disabled{opacity:.55;cursor:default}
.sbn-ui-dialog .sbn-ui-dialog-move{width:100%;text-align:left;padding:3px 2px;border:0;background:transparent;font:inherit;cursor:grab;touch-action:none;user-select:none}
.sbn-ui-dialog .sbn-ui-dialog-move.sbn-ui-dragging{cursor:grabbing}
.sbn-ui-dialog .sbn-ui-dialog-dismiss{flex:0 0 28px;min-height:28px;padding:0;border:0;background:transparent;font-size:20px;line-height:1}
.sbn-ui-dialog .sbn-ui-dialog-popout{flex:0 0 28px;min-height:28px;padding:0;border:0;background:transparent;font-size:15px;line-height:1;color:var(--sbn-ui-muted)}
.sbn-ui-dialog .sbn-ui-dialog-popout:hover{color:var(--sbn-ui-accent)}
@media(forced-colors:active){.sbn-ui-dialog :focus-visible,.sbn-ui-colour-field :focus-visible{outline-color:Highlight}}
.sbn-ui-dialog :focus-visible,.sbn-ui-colour-field :focus-visible{outline:var(--sbn-ui-focus-width,2px) solid var(--sbn-ui-accent);outline-offset:2px}
.sbn-ui-dialog input[aria-invalid=true]{border-color:var(--sbn-ui-danger)}
.sbn-ui-dialog fieldset{min-width:0;margin:8px 0;padding:10px;border:1px solid var(--sbn-ui-border);border-radius:10px}
.sbn-ui-dialog legend{padding:0 4px;color:var(--sbn-ui-muted)}
.sbn-ui-dialog p{margin:6px 0}
.sbn-ui-dialog pre{max-width:100%;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.sbn-ui-dialog table{border-collapse:collapse;width:100%}
.sbn-ui-dialog th,.sbn-ui-dialog td{padding:4px;border:1px solid var(--sbn-ui-border)}
.sbn-ui-colour-field{display:flex;align-items:flex-end;gap:6px;margin:6px 0;font:var(--sbn-ui-font-size)/1.4 Inter,system-ui,sans-serif;color:var(--sbn-ui-text)}
.sbn-ui-colour-field>label{flex:1;min-width:0;margin:0}
.sbn-ui-colour-field>label>input{display:block;margin-top:3px}
.sbn-ui-colour-field input[type=color]{width:36px;height:var(--sbn-ui-control-height);flex:0 0 36px;padding:2px}
.sbn-ui-colour-field>button{flex:0 0 auto;padding:4px 7px}
.sbn-ui-colour-channels{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.sbn-ui-colour-swatches{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:5px;margin:8px 0}
.sbn-ui-dialog .sbn-ui-colour-swatches button{padding:3px;min-width:0}
.sbn-ui-colour-swatches span{display:block;min-height:20px;border:1px solid var(--sbn-ui-border);border-radius:2px}
.sbn-ui-colour-previews{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:8px 0}
.sbn-ui-colour-preview{background:repeating-conic-gradient(#ddd 0% 25%,#fff 0% 50%) 0/12px 12px;border:1px solid var(--sbn-ui-border);border-radius:4px;overflow:hidden}
.sbn-ui-colour-preview>span{display:block;height:48px}
.sbn-ui-colour-preview-label{display:block;margin-bottom:3px;color:var(--sbn-ui-muted)}
.sbn-ui-number-field{min-width:0;margin:6px 0}
.sbn-ui-number-field>label{margin:0 0 3px}
.sbn-ui-number-controls{display:grid;grid-template-columns:minmax(0,1fr) 80px;gap:10px;align-items:center}
.sbn-ui-dialog .sbn-ui-number-controls input[type=range]{padding:0;min-width:0;width:100%;border:0;box-shadow:none;background:transparent;accent-color:var(--sbn-ui-accent);cursor:pointer}
@media(max-width:380px){.sbn-ui-layer{padding:6px}.sbn-ui-dialog{max-height:calc(100dvh - 12px)}.sbn-ui-layer[data-positioned]>.sbn-ui-dialog{width:min(var(--sbn-ui-dialog-width),calc(100% - 12px))}.sbn-ui-dialog-header,.sbn-ui-dialog-body{padding:8px}.sbn-ui-dialog-footer{padding:6px 32px 6px 8px}.sbn-ui-colour-channels{grid-template-columns:repeat(2,minmax(0,1fr))}}
`;
/** Install once per document without overriding any inherited theme. */
export function installUITheme(host) {
    const document = host.ownerDocument;
    if (!document.querySelector('style[data-sbn-ui-theme-styles]')) {
        const style = document.createElement('style');
        style.dataset.sbnUiThemeStyles = '';
        style.textContent = css;
        (document.head ?? document.documentElement).append(style);
    }
    host.classList.add('sbn-ui-theme');
}
/** Reject unknown/unbounded values atomically; switching theme clears old overrides. */
export function setUITheme(host, name, overrides = {}) {
    if (!UI_THEME_NAMES.includes(name))
        throw new Error('Unknown SBN interface theme');
    const validated = [];
    for (const [key, value] of Object.entries(overrides)) {
        if (!UI_THEME_TOKEN_NAMES.includes(key))
            throw new Error(`Unknown interface token: ${key}`);
        const token = key.slice('--sbn-ui-'.length);
        if (Object.hasOwn(metrics, token)) {
            const [, min, max] = metrics[token];
            if (typeof value !== 'number' || !Number.isFinite(value) || value < min || value > max)
                throw new Error(`${key} must be a number from ${min} to ${max}`);
            validated.push([key, `${value}px`]);
        }
        else {
            if (typeof value !== 'string' || !/^(?:#[\da-f]{3,4}|#[\da-f]{6}(?:[\da-f]{2})?|transparent)$/i.test(value))
                throw new Error(`${key} must be a hex colour or transparent`);
            validated.push([key, value]);
        }
    }
    installUITheme(host);
    host.dataset.sbnUiTheme = name;
    for (const key of UI_THEME_TOKEN_NAMES)
        host.style.removeProperty(key);
    for (const [key, value] of validated)
        host.style.setProperty(key, value);
}
/**
 * Display aids. A presentation profile sets text size, control size, focus-ring width, line spacing and motion
 * together; it is independent of the colour theme, except that the two high-contrast profiles also choose a
 * high-contrast theme. "system" follows the computer: light or dark, more contrast or forced colours, and reduced
 * motion. All values are SBN's own.
 */
export const UI_PRESENTATION_NAMES = ['system', 'standard', 'comfortable', 'contrast-light', 'contrast-dark', 'low-vision', 'large-targets', 'reduced-motion', 'compact'];
const presentations = {
    standard: { fontSize: 13, controlHeight: 32, focusWidth: 2, lineHeight: 1.45, motion: 'system' },
    comfortable: { fontSize: 15, controlHeight: 38, focusWidth: 2, lineHeight: 1.55, motion: 'system' },
    'contrast-light': { fontSize: 15, controlHeight: 38, focusWidth: 3, lineHeight: 1.55, motion: 'system', theme: 'contrast-light' },
    'contrast-dark': { fontSize: 15, controlHeight: 38, focusWidth: 3, lineHeight: 1.55, motion: 'system', theme: 'contrast-dark' },
    'low-vision': { fontSize: 20, controlHeight: 46, focusWidth: 4, lineHeight: 1.6, motion: 'reduce' },
    'large-targets': { fontSize: 15, controlHeight: 48, focusWidth: 3, lineHeight: 1.5, motion: 'reduce' },
    'reduced-motion': { fontSize: 13, controlHeight: 32, focusWidth: 2, lineHeight: 1.45, motion: 'reduce' },
    compact: { fontSize: 12, controlHeight: 28, focusWidth: 2, lineHeight: 1.35, motion: 'system' },
};
/** WCAG 2 contrast ratio of two #rrggbb colours (1 to 21); the same calculation the diagram renderer uses. */
export function contrastRatio(foreground, background) {
    const ratio = sharedContrastRatio(foreground.slice(0, 7), background.slice(0, 7));
    if (ratio === undefined)
        throw new Error('Expected #rrggbb colours: ' + foreground + ', ' + background);
    return ratio;
}
/** The colours of a theme, by token name, for checking and repair. */
export function uiThemeColours(name) {
    return Object.fromEntries(colourTokens.map((token, index) => [token, themes[name][index]]));
}
/** Resolve "system" choices against the computer's settings. */
export function resolveUIPreferences(preferences, media) {
    const dark = media('(prefers-color-scheme: dark)'), more = media('(prefers-contrast: more)') || media('(forced-colors: active)');
    const requested = preferences.presentation ?? 'system';
    const presentation = requested === 'system' ? (more ? (dark ? 'contrast-dark' : 'contrast-light') : 'standard') : requested;
    const profile = presentations[presentation];
    const theme = profile.theme ?? (preferences.theme && preferences.theme !== 'system' ? preferences.theme : more ? (dark ? 'contrast-dark' : 'contrast-light') : dark ? 'dark' : 'light');
    return { theme, presentation, reduceMotion: profile.motion === 'reduce' || media('(prefers-reduced-motion: reduce)') };
}
/** Apply display preferences live: theme, profile metrics, and data-sbn-motion. Unknown or out-of-range values are rejected. */
export function applyUIPreferences(host, preferences = {}) {
    if (preferences.theme !== undefined && preferences.theme !== 'system' && !UI_THEME_NAMES.includes(preferences.theme))
        throw new Error('Unknown SBN interface theme');
    if (preferences.presentation !== undefined && !UI_PRESENTATION_NAMES.includes(preferences.presentation))
        throw new Error('Unknown SBN presentation profile');
    const scale = preferences.textScale ?? 100;
    if (!Number.isFinite(scale) || scale < 75 || scale > 300)
        throw new Error('Text scale must be from 75 to 300 per cent');
    if (preferences.focusWidth !== undefined && (!Number.isFinite(preferences.focusWidth) || preferences.focusWidth < 2 || preferences.focusWidth > 8))
        throw new Error('Focus width must be from 2 to 8 pixels');
    const window = host.ownerDocument.defaultView;
    const applied = resolveUIPreferences(preferences, query => !!window?.matchMedia?.(query).matches);
    const profile = presentations[applied.presentation];
    const fontSize = Math.min(40, Math.max(10, Math.round(profile.fontSize * scale) / 100));
    setUITheme(host, applied.theme, {
        '--sbn-ui-font-size': fontSize,
        '--sbn-ui-control-height': Math.min(72, Math.max(profile.controlHeight, Math.round(fontSize * 2.4))),
        '--sbn-ui-focus-width': preferences.focusWidth ?? profile.focusWidth,
    });
    host.style.setProperty('--sbn-ui-line-height', String(profile.lineHeight));
    host.dataset.sbnUiPresentation = applied.presentation;
    if (applied.reduceMotion)
        host.dataset.sbnMotion = 'reduced';
    else
        delete host.dataset.sbnMotion;
    return applied;
}
/** Re-apply when the computer's settings change; returns a function that stops watching. */
export function watchUIPreferences(host, current, changed) {
    const window = host.ownerDocument.defaultView;
    if (!window?.matchMedia)
        return () => undefined;
    const lists = ['(prefers-color-scheme: dark)', '(prefers-contrast: more)', '(forced-colors: active)', '(prefers-reduced-motion: reduce)'].map(query => window.matchMedia(query));
    const listener = () => { const applied = applyUIPreferences(host, current()); changed?.(applied); };
    for (const list of lists)
        list.addEventListener('change', listener);
    return () => { for (const list of lists)
        list.removeEventListener('change', listener); };
}
//# sourceMappingURL=ui-theme.js.map