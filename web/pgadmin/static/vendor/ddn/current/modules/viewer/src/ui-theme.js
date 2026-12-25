import { contrastRatio as sharedContrastRatio } from '../../defaults/src/index.js';
/** Interface preferences only: these tokens never enter a DDN document. */
export const UI_THEME_NAMES = ['light', 'dark', 'midnight', 'warm', 'forest', 'graphite', 'contrast-light', 'contrast-dark'];
const colourTokens = ['bg', 'surface', 'input', 'text', 'muted', 'border', 'accent', 'accent-text', 'danger', 'shadow'];
const metrics = {
    'font-size': [13, 10, 40], 'control-height': [32, 24, 72], 'focus-width': [2, 2, 8],
    radius: [12, 0, 16], 'dialog-width': [480, 280, 560],
};
export const UI_THEME_TOKEN_NAMES = [...colourTokens, ...Object.keys(metrics)].map(name => `--ddn-ui-${name}`);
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
const themeProperties = (name) => colourTokens.map((token, index) => `--ddn-ui-${token}:${themes[name][index]}`).join(';');
const css = `
:root{${themeProperties('light')};${Object.entries(metrics).map(([key, values]) => `--ddn-ui-${key}:${values[0]}px`).join(';')}}
${UI_THEME_NAMES.map(name => `[data-ddn-ui-theme="${name}"]{${themeProperties(name)};color-scheme:${name === 'dark' || name === 'midnight' || name === 'graphite' || name === 'contrast-dark' ? 'dark' : 'light'}}`).join('\n')}
.ddn-ui-layer{position:fixed;inset:0;display:grid;align-items:center;justify-items:center;padding:12px;box-sizing:border-box;pointer-events:auto;background:var(--ddn-ui-shadow);isolation:isolate}
.ddn-ui-layer[data-modal=false]{pointer-events:none;background:transparent}
.ddn-ui-layer[data-positioned]>.ddn-ui-dialog{position:absolute;width:min(var(--ddn-ui-dialog-width),calc(100% - 24px))}
.ddn-ui-dialog{position:relative;box-sizing:border-box;display:grid;grid-template-rows:auto minmax(0,1fr) auto auto;width:min(var(--ddn-ui-dialog-width),100%);max-height:min(640px,calc(100vh - 24px));max-height:min(640px,calc(100dvh - 24px));min-height:0;overflow:hidden;background:var(--ddn-ui-surface);color:var(--ddn-ui-text);border:1px solid var(--ddn-ui-border);border-radius:var(--ddn-ui-radius);box-shadow:0 22px 64px var(--ddn-ui-shadow),0 2px 10px var(--ddn-ui-shadow);font:var(--ddn-ui-font-size)/1.4 Inter,system-ui,sans-serif;pointer-events:auto}
.ddn-ui-dialog[data-ddn-resized]{max-width:calc(100vw - 24px);max-height:calc(100dvh - 24px)}
.ddn-ui-dialog *,.ddn-ui-colour-field *{box-sizing:border-box}
.ddn-ui-icon{display:inline-block;width:16px;height:16px;min-height:0;flex:none;pointer-events:none;vertical-align:middle}
.ddn-ui-dialog-header{display:flex;align-items:center;gap:8px;padding:6px 10px;border-bottom:1px solid var(--ddn-ui-border)}
.ddn-ui-dialog-header h3{flex:1;min-width:0;margin:0;font-size:14px;line-height:1.4;font-weight:650;letter-spacing:-.015em;overflow-wrap:anywhere}
.ddn-ui-dialog-body{min-height:0;overflow:auto;overscroll-behavior:contain;padding:10px 12px}
.ddn-ui-dialog-footer{display:flex;flex-wrap:wrap;justify-content:flex-end;gap:6px;margin:0;padding:8px 34px 8px 12px;border-top:1px solid var(--ddn-ui-border);background:var(--ddn-ui-bg)}
.ddn-ui-dialog-error{color:var(--ddn-ui-danger);margin:0;padding:6px 12px;max-height:80px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.ddn-ui-dialog [hidden]{display:none!important}
.ddn-ui-dialog-error[hidden]{display:none}
.ddn-ui-dialog label{display:block;margin:6px 0}
.ddn-ui-dialog label>input,.ddn-ui-dialog label>select,.ddn-ui-dialog label>textarea{display:block;margin-top:3px}
.ddn-ui-dialog input:not([type=checkbox]):not([type=radio]),.ddn-ui-dialog select,.ddn-ui-dialog textarea,.ddn-ui-colour-field input{width:100%;min-width:0;min-height:var(--ddn-ui-control-height);padding:4px 7px;border:1px solid var(--ddn-ui-border);border-radius:8px;background:var(--ddn-ui-input);color:var(--ddn-ui-text);font:inherit}
.ddn-ui-dialog input[type=checkbox],.ddn-ui-dialog input[type=radio]{display:inline-block;width:auto;margin:0 6px 0 0;accent-color:var(--ddn-ui-accent)}
.ddn-ui-dialog textarea{min-height:88px;resize:vertical;white-space:pre-wrap}
.ddn-ui-dialog button,.ddn-ui-colour-field button{min-height:var(--ddn-ui-control-height);padding:4px 10px;border:1px solid var(--ddn-ui-border);border-radius:8px;background:var(--ddn-ui-input);color:var(--ddn-ui-text);font:inherit;cursor:pointer}
.ddn-ui-dialog button[data-ddn-apply]{background:var(--ddn-ui-accent);color:var(--ddn-ui-accent-text);border-color:var(--ddn-ui-accent)}
.ddn-ui-dialog button:not(:disabled):hover{border-color:var(--ddn-ui-accent)}
.ddn-ui-dialog button:disabled{opacity:.55;cursor:default}
.ddn-ui-dialog .ddn-ui-dialog-move{width:100%;text-align:left;padding:3px 2px;border:0;background:transparent;font:inherit;cursor:grab;touch-action:none;user-select:none}
.ddn-ui-dialog .ddn-ui-dialog-move.ddn-ui-dragging{cursor:grabbing}
.ddn-ui-dialog .ddn-ui-dialog-dismiss{flex:0 0 28px;min-height:28px;padding:0;border:0;background:transparent;font-size:20px;line-height:1}
.ddn-ui-dialog .ddn-ui-dialog-popout{flex:0 0 28px;min-height:28px;padding:0;border:0;background:transparent;font-size:15px;line-height:1;color:var(--ddn-ui-muted)}
.ddn-ui-dialog .ddn-ui-dialog-popout:hover{color:var(--ddn-ui-accent)}
@media(forced-colors:active){.ddn-ui-dialog :focus-visible,.ddn-ui-colour-field :focus-visible{outline-color:Highlight}}
.ddn-ui-dialog :focus-visible,.ddn-ui-colour-field :focus-visible{outline:var(--ddn-ui-focus-width,2px) solid var(--ddn-ui-accent);outline-offset:2px}
.ddn-ui-dialog input[aria-invalid=true]{border-color:var(--ddn-ui-danger)}
.ddn-ui-dialog fieldset{min-width:0;margin:8px 0;padding:10px;border:1px solid var(--ddn-ui-border);border-radius:10px}
.ddn-ui-dialog legend{padding:0 4px;color:var(--ddn-ui-muted)}
.ddn-ui-dialog p{margin:6px 0}
.ddn-ui-dialog pre{max-width:100%;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere}
.ddn-ui-dialog table{border-collapse:collapse;width:100%}
.ddn-ui-dialog th,.ddn-ui-dialog td{padding:4px;border:1px solid var(--ddn-ui-border)}
.ddn-ui-colour-field{display:flex;align-items:flex-end;gap:6px;margin:6px 0;font:var(--ddn-ui-font-size)/1.4 Inter,system-ui,sans-serif;color:var(--ddn-ui-text)}
.ddn-ui-colour-field>label{flex:1;min-width:0;margin:0}
.ddn-ui-colour-field>label>input{display:block;margin-top:3px}
.ddn-ui-colour-field input[type=color]{width:36px;height:var(--ddn-ui-control-height);flex:0 0 36px;padding:2px}
.ddn-ui-colour-field>button{flex:0 0 auto;padding:4px 7px}
.ddn-ui-colour-channels{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.ddn-ui-colour-swatches{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:5px;margin:8px 0}
.ddn-ui-dialog .ddn-ui-colour-swatches button{padding:3px;min-width:0}
.ddn-ui-colour-swatches span{display:block;min-height:20px;border:1px solid var(--ddn-ui-border);border-radius:2px}
.ddn-ui-colour-previews{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:8px 0}
.ddn-ui-colour-preview{background:repeating-conic-gradient(#ddd 0% 25%,#fff 0% 50%) 0/12px 12px;border:1px solid var(--ddn-ui-border);border-radius:4px;overflow:hidden}
.ddn-ui-colour-preview>span{display:block;height:48px}
.ddn-ui-colour-preview-label{display:block;margin-bottom:3px;color:var(--ddn-ui-muted)}
.ddn-ui-number-field{min-width:0;margin:6px 0}
.ddn-ui-number-field>label{margin:0 0 3px}
.ddn-ui-number-controls{display:grid;grid-template-columns:minmax(0,1fr) 80px;gap:10px;align-items:center}
.ddn-ui-dialog .ddn-ui-number-controls input[type=range]{padding:0;min-width:0;width:100%;border:0;box-shadow:none;background:transparent;accent-color:var(--ddn-ui-accent);cursor:pointer}
@media(max-width:380px){.ddn-ui-layer{padding:6px}.ddn-ui-dialog{max-height:calc(100dvh - 12px)}.ddn-ui-layer[data-positioned]>.ddn-ui-dialog{width:min(var(--ddn-ui-dialog-width),calc(100% - 12px))}.ddn-ui-dialog-header,.ddn-ui-dialog-body{padding:8px}.ddn-ui-dialog-footer{padding:6px 32px 6px 8px}.ddn-ui-colour-channels{grid-template-columns:repeat(2,minmax(0,1fr))}}
`;
/** Install once per document without overriding any inherited theme. */
export function installUITheme(host) {
    const document = host.ownerDocument;
    if (!document.querySelector('style[data-ddn-ui-theme-styles]')) {
        const style = document.createElement('style');
        style.dataset.ddnUiThemeStyles = '';
        style.textContent = css;
        (document.head ?? document.documentElement).append(style);
    }
    host.classList.add('ddn-ui-theme');
}
/** Reject unknown/unbounded values atomically; switching theme clears old overrides. */
export function setUITheme(host, name, overrides = {}) {
    if (!UI_THEME_NAMES.includes(name))
        throw new Error('Unknown DDN interface theme');
    const validated = [];
    for (const [key, value] of Object.entries(overrides)) {
        if (!UI_THEME_TOKEN_NAMES.includes(key))
            throw new Error(`Unknown interface token: ${key}`);
        const token = key.slice('--ddn-ui-'.length);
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
    host.dataset.ddnUiTheme = name;
    for (const key of UI_THEME_TOKEN_NAMES)
        host.style.removeProperty(key);
    for (const [key, value] of validated)
        host.style.setProperty(key, value);
}
/**
 * Display aids. A presentation profile sets text size, control size, focus-ring width, line spacing and motion
 * together; it is independent of the colour theme, except that the two high-contrast profiles also choose a
 * high-contrast theme. "system" follows the computer: light or dark, more contrast or forced colours, and reduced
 * motion. All values are DDN's own.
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
/** Apply display preferences live: theme, profile metrics, and data-ddn-motion. Unknown or out-of-range values are rejected. */
export function applyUIPreferences(host, preferences = {}) {
    if (preferences.theme !== undefined && preferences.theme !== 'system' && !UI_THEME_NAMES.includes(preferences.theme))
        throw new Error('Unknown DDN interface theme');
    if (preferences.presentation !== undefined && !UI_PRESENTATION_NAMES.includes(preferences.presentation))
        throw new Error('Unknown DDN presentation profile');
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
        '--ddn-ui-font-size': fontSize,
        '--ddn-ui-control-height': Math.min(72, Math.max(profile.controlHeight, Math.round(fontSize * 2.4))),
        '--ddn-ui-focus-width': preferences.focusWidth ?? profile.focusWidth,
    });
    host.style.setProperty('--ddn-ui-line-height', String(profile.lineHeight));
    host.dataset.ddnUiPresentation = applied.presentation;
    if (applied.reduceMotion)
        host.dataset.ddnMotion = 'reduced';
    else
        delete host.dataset.ddnMotion;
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