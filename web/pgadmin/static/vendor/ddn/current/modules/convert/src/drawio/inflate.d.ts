export interface Inflated {
    readonly bytes: Uint8Array;
    readonly error?: string;
}
export declare const INFLATE_LIMITS: {
    readonly bytes: 20000000;
    readonly blocks: 100000;
};
/** Decompress raw DEFLATE data (no zlib or gzip header). */
export declare function inflateRaw(input: Uint8Array, maxBytes?: number): Inflated;
/** Decode base64 (standard or URL-safe alphabet; whitespace and missing padding tolerated). Undefined for anything else. */
export declare function decodeBase64(text: string): Uint8Array | undefined;
