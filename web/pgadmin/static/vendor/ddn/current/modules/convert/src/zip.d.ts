export declare const ZIP_LIMITS: {
    readonly entries: 2000;
    readonly bytes: 50000000;
};
export interface ZipEntry {
    /** The path inside the archive, with `/` separators. A name that ends in `/` is a directory. */
    readonly name: string;
    readonly directory: boolean;
    readonly bytes: Uint8Array;
}
export interface ZipRead {
    readonly entries: readonly ZipEntry[];
    /** Set when the archive could not be read; `entries` is then empty. */
    readonly error?: string;
}
/** What to write: a name that ends in `/` is a directory entry (its bytes are ignored). */
export interface ZipItem {
    readonly name: string;
    readonly bytes?: Uint8Array;
}
/** CRC-32 (the zip and PNG one: polynomial 0xEDB88320), as an unsigned number. */
export declare function crc32(bytes: Uint8Array): number;
export declare function readZip(input: Uint8Array): ZipRead;
/**
 * Write a zip with every entry STORED (not compressed). The output is deterministic: a fixed time stamp (1980-01-01 00:00),
 * the entries in the order given, names in UTF-8. Throws only for input no zip can hold (a name over 65535 bytes, more than
 * 65535 entries, an entry or archive over 4 GB).
 */
export declare function writeZip(items: readonly ZipItem[]): Uint8Array;
