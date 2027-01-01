// A small zip reader and a STORED-only zip writer for the BCF converter. Dependency-free; runs in Node and in the browser.
// The reader never throws: a bad, hostile or unsupported archive returns an error message and no entries. It reads stored and
// DEFLATE entries (with the inflater written for draw.io), refuses zip64, encrypted entries, unsafe paths, more than 2,000
// entries or more than 50 MB once inflated, and checks every entry's size and CRC-32. The limits are checked against the
// central directory before anything is inflated, and the rest of the byte budget is handed to the inflater, so a zip bomb
// costs a bounded amount of memory and time.
import { inflateRaw } from './drawio/inflate.js';
export const ZIP_LIMITS = { entries: 2000, bytes: 50_000_000 };
const CRC_TABLE = (() => {
    const table = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
        let c = n;
        for (let k = 0; k < 8; k++)
            c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
        table[n] = c >>> 0;
    }
    return table;
})();
/** CRC-32 (the zip and PNG one: polynomial 0xEDB88320), as an unsigned number. */
export function crc32(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; i++)
        c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
}
const u16 = (b, at) => b[at] | (b[at + 1] << 8);
const u32 = (b, at) => (b[at] | (b[at + 1] << 8) | (b[at + 2] << 16) | (b[at + 3] << 24)) >>> 0;
export function readZip(input) {
    const fail = (error) => ({ entries: [], error });
    try {
        const b = input;
        if (b.length < 22)
            return fail('This is not a zip file (too short)');
        // The end-of-central-directory record is in the last 22 + 65535 bytes.
        let eocd = -1;
        for (let at = b.length - 22, stop = Math.max(0, b.length - 22 - 65535); at >= stop; at--) {
            if (b[at] === 0x50 && b[at + 1] === 0x4b && b[at + 2] === 5 && b[at + 3] === 6 && at + 22 + u16(b, at + 20) <= b.length) {
                eocd = at;
                break;
            }
        }
        if (eocd < 0)
            return fail('This is not a zip file (no end-of-archive record)');
        if (eocd >= 20 && u32(b, eocd - 20) === 0x07064b50)
            return fail('Zip64 archives are not supported');
        const total = u16(b, eocd + 10), size = u32(b, eocd + 12), offset = u32(b, eocd + 16);
        if (u16(b, eocd + 4) !== 0 || u16(b, eocd + 6) !== 0)
            return fail('Zip archives split over several files are not supported');
        if (total === 0xffff || size === 0xffffffff || offset === 0xffffffff)
            return fail('Zip64 archives are not supported');
        if (total > ZIP_LIMITS.entries)
            return fail(`The archive has ${total} entries; more than ${ZIP_LIMITS.entries} are refused`);
        if (offset + size > eocd)
            return fail('The zip directory is damaged (it points outside the file)');
        const items = [];
        const seen = new Set();
        let pos = offset, declared = 0;
        const decoder = new TextDecoder('utf-8');
        for (let k = 0; k < total; k++) {
            if (pos + 46 > eocd || u32(b, pos) !== 0x02014b50)
                return fail('The zip directory is damaged');
            const flags = u16(b, pos + 8), method = u16(b, pos + 10), crc = u32(b, pos + 16), csize = u32(b, pos + 20), usize = u32(b, pos + 24);
            const nlen = u16(b, pos + 28), xlen = u16(b, pos + 30), clen = u16(b, pos + 32), local = u32(b, pos + 42);
            if (pos + 46 + nlen + xlen + clen > eocd)
                return fail('The zip directory is damaged');
            const name = decoder.decode(b.subarray(pos + 46, pos + 46 + nlen));
            pos += 46 + nlen + xlen + clen;
            if (flags & 1 || flags & 0x40)
                return fail(`The entry "${name}" is encrypted; encrypted archives are not supported`);
            if (csize === 0xffffffff || usize === 0xffffffff || local === 0xffffffff)
                return fail('Zip64 archives are not supported');
            if (method !== 0 && method !== 8)
                return fail(`The entry "${name}" uses compression method ${method}; only stored and deflate are supported`);
            if (name.includes('\\') || name.startsWith('/') || /^[A-Za-z]:/.test(name) || name.split('/').some(part => part === '..') || /[\u0000-\u001f]/.test(name))
                return fail(`The entry "${name}" has an unsafe path; the archive is refused`);
            if (seen.has(name))
                return fail(`The entry "${name}" appears twice; the archive is refused`);
            seen.add(name);
            declared += usize;
            if (declared > ZIP_LIMITS.bytes)
                return fail(`The archive expands past ${ZIP_LIMITS.bytes / 1_000_000} MB; it is not read (a zip bomb, or a very large package)`);
            items.push({ name, method, crc, csize, usize, local });
        }
        // Second pass: the data.
        const entries = [];
        let budget = ZIP_LIMITS.bytes;
        for (const item of items) {
            const directory = item.name.endsWith('/');
            if (item.local + 30 > b.length || u32(b, item.local) !== 0x04034b50)
                return fail(`The entry "${item.name}" has a damaged header`);
            const start = item.local + 30 + u16(b, item.local + 26) + u16(b, item.local + 28);
            if (start + item.csize > offset)
                return fail(`The entry "${item.name}" points outside the file`);
            const packed = b.subarray(start, start + item.csize);
            let bytes;
            if (item.method === 0) {
                if (item.csize !== item.usize)
                    return fail(`The entry "${item.name}" has inconsistent sizes`);
                bytes = packed;
            }
            else {
                const out = inflateRaw(packed, Math.min(budget, item.usize));
                if (out.error)
                    return fail(`The entry "${item.name}" cannot be read: ${out.error}`);
                bytes = out.bytes;
            }
            if (bytes.length !== item.usize)
                return fail(`The entry "${item.name}" has a different size from the one the archive declares`);
            if (crc32(bytes) !== item.crc)
                return fail(`The entry "${item.name}" is damaged (its checksum does not match)`);
            budget -= bytes.length;
            entries.push({ name: item.name, directory, bytes: directory ? new Uint8Array(0) : bytes });
        }
        return { entries };
    }
    catch {
        return fail('The zip file could not be read');
    }
}
/**
 * Write a zip with every entry STORED (not compressed). The output is deterministic: a fixed time stamp (1980-01-01 00:00),
 * the entries in the order given, names in UTF-8. Throws only for input no zip can hold (a name over 65535 bytes, more than
 * 65535 entries, an entry or archive over 4 GB).
 */
export function writeZip(items) {
    const encoder = new TextEncoder();
    if (items.length > 0xffff)
        throw new Error('A zip holds at most 65535 entries here');
    const chunks = [], central = [];
    let offset = 0;
    for (const item of items) {
        const name = encoder.encode(item.name), data = item.name.endsWith('/') ? new Uint8Array(0) : item.bytes ?? new Uint8Array(0);
        if (name.length > 0xffff || data.length > 0xfffffffe || offset > 0xfffffffe)
            throw new Error('This entry is too large for a zip (zip64 is not supported)');
        const crc = crc32(data);
        const local = new Uint8Array(30 + name.length), lv = new DataView(local.buffer);
        lv.setUint32(0, 0x04034b50, true);
        lv.setUint16(4, 20, true);
        lv.setUint16(6, 0x0800, true);
        lv.setUint16(8, 0, true);
        lv.setUint16(10, 0, true);
        lv.setUint16(12, 33, true);
        lv.setUint32(14, crc, true);
        lv.setUint32(18, data.length, true);
        lv.setUint32(22, data.length, true);
        lv.setUint16(26, name.length, true);
        lv.setUint16(28, 0, true);
        local.set(name, 30);
        const entry = new Uint8Array(46 + name.length), cv = new DataView(entry.buffer);
        cv.setUint32(0, 0x02014b50, true);
        cv.setUint16(4, 20, true);
        cv.setUint16(6, 20, true);
        cv.setUint16(8, 0x0800, true);
        cv.setUint16(10, 0, true);
        cv.setUint16(12, 0, true);
        cv.setUint16(14, 33, true);
        cv.setUint32(16, crc, true);
        cv.setUint32(20, data.length, true);
        cv.setUint32(24, data.length, true);
        cv.setUint16(28, name.length, true);
        cv.setUint32(38, item.name.endsWith('/') ? 0x10 : 0, true);
        cv.setUint32(42, offset, true);
        entry.set(name, 46);
        chunks.push(local, data);
        central.push(entry);
        offset += local.length + data.length;
    }
    const directorySize = central.reduce((n, c) => n + c.length, 0);
    if (offset + directorySize > 0xfffffffe)
        throw new Error('This archive is too large for a zip (zip64 is not supported)');
    const end = new Uint8Array(22), ev = new DataView(end.buffer);
    ev.setUint32(0, 0x06054b50, true);
    ev.setUint16(8, items.length, true);
    ev.setUint16(10, items.length, true);
    ev.setUint32(12, directorySize, true);
    ev.setUint32(16, offset, true);
    const all = [...chunks, ...central, end], out = new Uint8Array(offset + directorySize + 22);
    let at = 0;
    for (const part of all) {
        out.set(part, at);
        at += part.length;
    }
    return out;
}
//# sourceMappingURL=zip.js.map