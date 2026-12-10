/**
 * Interface languages (part C). Every interface string is looked up by key in a message catalogue. English is the
 * source catalogue and reproduces the interface exactly. Other catalogues are registered at run time, so a page can
 * load only the language it needs.
 *
 * Templates use `{name}` placeholders; a parameter value `@key` is looked up in turn. A key may have plural forms as `key#one`, `key#other`, … (CLDR categories);
 * `t(key, {count})` picks the form with Intl.PluralRules. Lookup falls back from the locale (fr-CA) to its language
 * (fr), then to English, then to the key itself.
 *
 * Two pseudo-locales are generated from English, for testing only:
 * - `en-XA`: accented, about 35 % longer and bracketed, to prove every string is translatable and every layout
 *   survives longer text;
 * - `ar-XB`: the same text, right to left, to prove the interface mirrors.
 *
 * Only the interface is translated. Words drawn inside diagrams, exports and diagnostics codes are not.
 */
export type Messages = Readonly<Record<string, string>>;
type Params = Readonly<Record<string, string | number>>;
/** The pseudo-locales, generated from English. */
export declare const PSEUDO_LOCALES: readonly string[];
/**
 * Translations are external resources (a classic script per language beside the tool, like the optional fonts), so
 * a page loads only the language it needs and the tool still works, in English, when the pack is absent. The pack's
 * loader script defines `DDN_LANGUAGES` (the index) and `DDN_LOAD_LANGUAGE(locale)`; either may arrive after this
 * module has started, so everything here reads them when it is used.
 */
export interface LanguageEntry {
    readonly locale: string;
    readonly name: string;
    readonly direction?: 'ltr' | 'rtl'; /** Machine-drafted and not yet reviewed by a person. */
    readonly draft?: boolean;
}
/** The index of external languages, when the pack is present. */
export declare function languageIndex(): readonly LanguageEntry[];
/** What the index says about a language (its own name, draft status), if it is listed. */
export declare function languageInfo(locale: string): LanguageEntry | undefined;
/** Be told when the pack's index arrives after startup (the loader script ran late). */
export declare function onLanguageIndex(listener: () => void): () => void;
/** Load an external language's catalogue (once). Resolves true when it is registered, false when it cannot be loaded. */
export declare function loadLocale(locale: string): Promise<boolean>;
/** Add or extend a catalogue. English keys are the full set; other catalogues may be partial. */
export declare function registerCatalogue(locale: string, messages: Messages): void;
/** Locales that have a catalogue or are listed in the pack's index (English first), plus the pseudo-locales. */
export declare function availableLocales(): readonly string[];
export declare function currentLocale(): string;
/** The language actually on screen: the current one once its catalogue is loaded, English until then (or if it cannot load). */
export declare function displayedLocale(): string;
/** 'rtl' for right-to-left locales (including the pseudo-locale ar-XB), otherwise 'ltr'. */
export declare function directionOf(locale?: string): 'ltr' | 'rtl';
/** Pseudo-translate a template: accent letters outside {placeholders}, pad by about 35 %, and bracket it. */
export declare function pseudo(template: string): string;
/** Does the English catalogue define this key (or its plural forms)? */
export declare function hasMessage(key: string): boolean;
/** The interface text for a key in the current locale, with {placeholders} filled in. Unknown keys return the key. */
export declare function t(key: string, params?: Params): string;
/**
 * Diagnostics keep their stable `code` and their English `message` (what verifier reports, files and tests see). The
 * screen shows the catalogue's template for `diagnostic.<code>` when there is one, and the English message otherwise.
 * Diagnostics that carry values need a `params` field and a template with placeholders; those come with the translations.
 */
export declare function diagnosticText(diagnostic: {
    readonly code?: string;
    readonly message: string;
    readonly params?: Params;
}): string;
/** A number in the interface's locale (for counts and sizes in the interface, not in diagrams). English keeps plain digits, exactly as the interface always showed them. */
export declare function formatNumber(value: number, options?: Intl.NumberFormatOptions): string;
/**
 * Choose the interface locale, in order: a saved choice, a requested one (such as ?lang=), the computer's preferred
 * languages, then English. Only locales with a catalogue (or pseudo-locales) are chosen.
 */
export declare function chooseLocale(options: {
    saved?: string | null;
    requested?: string | null;
    preferred?: readonly string[];
}): string;
/**
 * Switch the interface language live; listeners re-label what they own. An external language is loaded first. Until it
 * arrives the interface shows English, and it is re-labelled when the catalogue registers. If it cannot be loaded the
 * interface stays in English (the language is still recorded, so a saved choice is retried next time).
 */
export declare function setLocale(locale: string): void;
export declare function onLocaleChange(listener: (locale: string) => void): () => void;
/** Attribute naming the key for an element's text, and the attributes that can carry keys for their own values. */
declare const attributeKeys: readonly ["aria-label", "title", "placeholder", "alt"];
/**
 * Label an element from the catalogue and remember the key, so `relabel` can update it live.
 * `what` is 'text' for the text content, or an attribute name.
 */
export declare function label<T extends Element>(element: T, key: string, what?: 'text' | typeof attributeKeys[number], params?: Params): T;
/** Re-label every keyed element under `root` in the current locale. */
export declare function relabel(root: ParentNode): void;
export {};
