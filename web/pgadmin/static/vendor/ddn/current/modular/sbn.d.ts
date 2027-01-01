// SPDX-License-Identifier: GPL-2.0-or-later
// Types for the two browser globals of the SBN tools: SBN_LOADER (the modular loader) and SBN (the standalone tool pages), and for
// the objects SBN_LOADER.loadEntry() hands back. Written by hand from the entry modules; the data types come from the three
// standard declaration files in ./sbn-types/ (copies of standard/utilities/contracts), which ship beside this file.
//
// Use it from a script with: /// <reference path="sbn.d.ts" />   (or list it in "files" or "include" of your tsconfig.json).
// It needs the DOM library ("lib": ["dom"]).
//
// Each name carries a stability word. @stable: kept working across 1.x; changes are announced in CHANGELOG.md.
// @experimental: may change in any release. @internal: not for use. See docs/SBN/MODULAR-DISTRIBUTION.md, "API stability".
import type * as Core from './sbn-types/core.js';
import type * as Browser from './sbn-types/browser.js';

export type { Core, Browser };

/** What every converter resolves with: SBN text, the chosen diagram type, and a report of what was approximated or left out. */
export type ConversionResult = Core.ConversionResult;

/** Checking SBN text. This part is in the verifier entry and in every other entry too. */
export interface SBNTextApi {
  /** @stable Builds a source set from one SBN text, or from file names mapped to texts. */
  createSourceSet: typeof Core.createSourceSet;
  /** @stable Checks SBN text in one call. It throws for empty or invalid input and returns diagnostics for bad SBN. */
  verifyText: typeof Core.verifyText;
}

/** The converters. Each loads the optional converter pack (sbn-convert.js) on first use and resolves, never rejects, when it is missing. */
export interface SBNConverterApi {
  /** @experimental */ fromMermaid: typeof Core.fromMermaid;
  /** @experimental */ fromDot: typeof Core.fromDot;
  /** @experimental */ fromPlantUml: typeof Core.fromPlantUml;
  /** @experimental */ fromStructurizr: typeof Core.fromStructurizr;
  /** @experimental */ fromBpmn: typeof Core.fromBpmn;
  /** @experimental */ fromGraphMl: typeof Core.fromGraphMl;
  /** @experimental */ fromDrawio: typeof Core.fromDrawio;
}

/** SBN_LOADER.loadEntry('api:verifier'). */
export interface SBNVerifierApi extends SBNTextApi {
  /** @experimental */ createVerifier: typeof Core.createVerifier;
  /** @experimental */ verifySourcesWithModel: typeof Core.verifySourcesWithModel;
  /** @stable */ createBrowserRuntimeOptions: typeof Browser.createBrowserRuntimeOptions;
  /** @experimental */ createModularRuntimeOptions: typeof Browser.createModularRuntimeOptions;
}

/** SBN_LOADER.loadEntry('api:viewer'). */
export interface SBNViewerApi extends SBNVerifierApi {
  /** @stable */ createViewer: typeof Browser.createViewer;
  /** @stable */ createRuntime: typeof Core.createRuntime;
  /** @internal */ getViewerHandle: typeof Browser.getViewerHandle;
}

/** SBN_LOADER.loadEntry('api:designer'): the viewer entry plus the designer, the command service and the converters. */
export interface SBNDesignerApi extends SBNViewerApi, SBNConverterApi {
  /** @experimental The host must supply an AuthorityProvider. */ createDesigner: typeof Browser.createDesigner;
  /** @experimental */ createCommandService: typeof Core.createCommandService;
}

/**
 * The SBN global that the standalone tool pages (viewer, visual designer, verifier) set. Which names exist depends on the page:
 * the verifier page has only the checking functions, the viewer page adds the viewer and runtime, the designer page adds the
 * designer, the command service and the converters. The complete edition adds the profile analysis functions. The modular pages
 * set it to the matching api:* entry.
 */
export interface SBNGlobal extends SBNTextApi, Partial<SBNConverterApi> {
  /** @experimental */ createVerifier?: typeof Core.createVerifier;
  /** @stable */ createRuntime?: typeof Core.createRuntime;
  /** @stable */ createViewer?: typeof Browser.createViewer;
  /** @internal */ getViewerHandle?: typeof Browser.getViewerHandle;
  /** @stable The edition's profiles with the browser executor (not on the verifier page). */ createBrowserRuntimeOptions?: typeof Browser.createBrowserRuntimeOptions;
  /** @experimental Native edition pages. */ createNativeRuntimeOptions?: typeof Core.createNativeRuntimeOptions;
  /** @experimental Complete edition pages. */ createCompleteRuntimeOptions?: typeof Core.createCompleteRuntimeOptions;
  /** @experimental Complete edition pages. */ createCompletePresentationPack?: typeof Core.createCompletePresentationPack;
  /** @experimental Modular pages. */ createModularRuntimeOptions?: typeof Browser.createModularRuntimeOptions;
  /** @experimental Modular pages. */ verifySourcesWithModel?: typeof Core.verifySourcesWithModel;
  /** @experimental Complete edition pages. */ analyzeProfile?: typeof Core.analyzeProfile;
  /** @experimental Designer pages. */ createDesigner?: typeof Browser.createDesigner;
  /** @experimental Designer pages. */ createCommandService?: typeof Core.createCommandService;
}

/** The names SBN_LOADER.loadEntry knows for the embed API. */
export type SBNApiEntry = 'api:viewer' | 'api:designer' | 'api:verifier';

/** What SBN_LOADER.describe() reports. */
export interface SBNLoaderDescription {
  readonly version: string;
  readonly hash: string;
  readonly loadedEntries: readonly string[];
  readonly pendingEntries: readonly string[];
  readonly pendingChunks: readonly string[];
  readonly registry: unknown;
}

/** The modular loader (sbn-loader.js). A classic script that sets SBN_LOADER on the page. */
export interface SBNLoader {
  /** @stable The release version the loader belongs to. */
  readonly version: string;
  /** @stable The release hash; a loader and its chunks must come from the same release. */
  readonly hash: string;
  /** @internal The generated release manifest. */
  readonly manifest: Readonly<Record<string, unknown>>;
  /** @stable Resolves when the entry named by the script's data-entry attribute has loaded (at once when there is none). */
  readonly ready: Promise<void>;
  /** @stable Loads one entry and resolves with its exports. Rejects after 15 seconds or when a chunk fails. */
  loadEntry(alias: 'api:viewer'): Promise<SBNViewerApi>;
  loadEntry(alias: 'api:designer'): Promise<SBNDesignerApi>;
  loadEntry(alias: 'api:verifier'): Promise<SBNVerifierApi>;
  /** @internal Any other entry alias from the manifest; its exports are not part of the API. */
  loadEntry(alias: string): Promise<Readonly<Record<string, unknown>>>;
  /** @experimental Loads an entry's files without running it (the worker uses this). */
  prepareEntry(alias: string): Promise<void>;
  /** @internal Creates the computation worker from loaded entries. */
  worker(alias: string, initializerAliases?: readonly string[]): Worker;
  /** @experimental What is loaded and what is loading. */
  describe(): SBNLoaderDescription;
}

declare global {
  /** The modular loader. Present after sbn-loader.js has run. */
  // eslint-disable-next-line no-var
  var SBN_LOADER: SBNLoader;
  /** The tool API on a standalone tool page (viewer, visual designer, verifier). Not set by the modular loader. */
  // eslint-disable-next-line no-var
  var SBN: SBNGlobal;
}
