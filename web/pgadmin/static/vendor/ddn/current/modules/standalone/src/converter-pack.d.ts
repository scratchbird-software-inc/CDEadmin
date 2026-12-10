import type { ConversionResult } from '../../convert/src/index.js';
/** Convert Mermaid text to DDN with the converter pack. Resolves with an explanation, never an error, when the pack is missing. */
export declare function fromMermaid(text: string): Promise<ConversionResult>;
