import type { ConversionResult } from '../../convert/src/index.js';
import type { Runtime, RuntimeOptions, SourceSet, Verifier } from '@sbn/types';
import type { Designer, Viewer, AssetProvider } from '@sbn/types/browser';
import './messages-diagnostics-en.js';
export interface ShellFactories {
    mode: 'viewer' | 'designer' | 'verifier';
    edition?: 'native' | 'complete';
    options: () => RuntimeOptions;
    verifier: (options: RuntimeOptions) => Verifier;
    viewer?: (element: HTMLElement, options: {
        runtimeOptions: RuntimeOptions;
        assets: AssetProvider;
    }) => Viewer;
    designer?: (viewer: Viewer) => Designer;
    newDiagram?: (viewer: Viewer, create: (source: string) => Promise<void>) => void;
    getRuntime?: (viewer: Viewer) => Runtime;
    initial?: {
        sources: SourceSet;
        view?: string | undefined;
        assets?: Readonly<Record<string, {
            text: string;
            mime: string;
        }>>;
    };
    ready?: (state: {
        viewer?: Viewer;
        designer?: Designer;
        verifier?: Verifier;
    }) => void;
    /** Converters into SBN; given by editions that offer File > Import from Mermaid… (kept out of the viewers). */
    fromMermaid?: (text: string) => ConversionResult | Promise<ConversionResult>;
}
export declare function mountShell(factories: ShellFactories): void;
