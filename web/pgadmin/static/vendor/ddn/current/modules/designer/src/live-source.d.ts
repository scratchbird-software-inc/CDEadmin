import type { Diagnostic, Runtime, SourceSet, TaskOptions } from '@ddn/types';
import type { Designer } from '@ddn/types/browser';
export { replaceKeepingCaret } from '../../viewer/src/text-area.js';
import './messages-parts-en.js';
/** The working source set: the runtime's files with one file's text replaced. */
export declare function withFileText(sources: SourceSet, file: string, text: string): SourceSet;
/** Decode-only check: the diagnostics, and whether the text is free of errors. */
export declare function checkSource(sources: SourceSet): {
    readonly diagnostics: readonly Diagnostic[];
    readonly valid: boolean;
};
export type LiveApplyResult = {
    readonly kind: 'applied' | 'unchanged' | 'superseded';
} | {
    readonly kind: 'rejected';
    readonly diagnostics: readonly Diagnostic[];
};
/**
 * Applies new text for one or more files as one edit-source command (one undo step). `current()` reports
 * whether the caller's text is still the latest; when it is not, the prepared command is discarded and the
 * result is "superseded" (the caller applies again later).
 */
export declare function applySourceTexts(designer: Designer, runtime: Runtime, texts: ReadonlyMap<string, string>, current: () => boolean, task?: TaskOptions): Promise<LiveApplyResult>;
export interface LiveSourceOptions {
    readonly editor: HTMLTextAreaElement;
    readonly designer: Designer;
    readonly runtime: Runtime;
    /** The file the text area shows. */
    file(): string;
    onDiagnostics(diagnostics: readonly Diagnostic[]): void;
    onStatus?(text: string): void;
    /** True while the host must not apply (for example while a new document is opening). */
    blocked?(): boolean;
    /** Called after the text area was rewritten from the diagram. */
    onSynced?(sources: SourceSet): void;
    readonly delay?: number;
}
export interface LiveSource {
    dirty(): boolean;
    conflict(): boolean;
    /** Applies the current text at once (Ctrl+Enter). */
    applyNow(): Promise<void>;
    /** Rewrites the text area from the diagram, discarding unapplied text. */
    reload(): void;
    destroy(): void;
}
export declare function createLiveSource(options: LiveSourceOptions): LiveSource;
