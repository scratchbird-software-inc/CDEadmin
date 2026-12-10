// A small synchronous raw-DEFLATE decompressor (RFC 1951: stored, fixed and dynamic Huffman blocks) and a base64 reader,
// for draw.io's compressed pages. Dependency-free; runs in Node and in the browser. Never throws: bad, truncated or
// oversized input returns an error message and whatever was decoded before it. The output size and the number of blocks
// are capped, so a decompression bomb costs a bounded amount of memory and time.
export const INFLATE_LIMITS = { bytes: 20_000_000, blocks: 100_000 };
const LENGTH_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LENGTH_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DIST_EXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
const CODE_LENGTH_ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];
/** Build a code from its lengths; undefined when the lengths over-subscribe the code space. Incomplete codes are allowed. */
function build(lengths, n) {
    const count = new Uint16Array(16), symbol = new Uint16Array(n), offs = new Uint16Array(16);
    for (let s = 0; s < n; s++)
        count[lengths[s]]++;
    let left = 1;
    for (let len = 1; len < 16; len++) {
        left <<= 1;
        left -= count[len];
        if (left < 0)
            return undefined;
    }
    for (let len = 1; len < 15; len++)
        offs[len + 1] = offs[len] + count[len];
    for (let s = 0; s < n; s++)
        if (lengths[s])
            symbol[offs[lengths[s]]++] = s;
    return { count, symbol };
}
let fixedLit, fixedDist;
function fixedCodes() {
    if (!fixedLit || !fixedDist) {
        const l = new Uint8Array(288);
        l.fill(8, 0, 144);
        l.fill(9, 144, 256);
        l.fill(7, 256, 280);
        l.fill(8, 280, 288);
        fixedLit = build(l, 288);
        fixedDist = build(new Uint8Array(30).fill(5), 30);
    }
    return [fixedLit, fixedDist];
}
class Failure {
    message;
    constructor(message) {
        this.message = message;
    }
}
/** Decompress raw DEFLATE data (no zlib or gzip header). */
export function inflateRaw(input, maxBytes = INFLATE_LIMITS.bytes) {
    let out = new Uint8Array(Math.min(Math.max(input.length * 4, 1024), maxBytes)), outLen = 0;
    let pos = 0, bitBuf = 0, bitCnt = 0;
    const bits = (need) => {
        while (bitCnt < need) {
            if (pos >= input.length)
                throw new Failure('The compressed data ends too soon (truncated)');
            bitBuf |= input[pos++] << bitCnt;
            bitCnt += 8;
        }
        const value = bitBuf & ((1 << need) - 1);
        bitBuf >>>= need;
        bitCnt -= need;
        return value;
    };
    const decode = (h) => {
        let code = 0, first = 0, index = 0;
        for (let len = 1; len < 16; len++) {
            code |= bits(1);
            const count = h.count[len];
            if (code - count < first)
                return h.symbol[index + (code - first)];
            index += count;
            first += count;
            first <<= 1;
            code <<= 1;
        }
        throw new Failure('The compressed data has an invalid code');
    };
    const room = (extra) => {
        if (outLen + extra > maxBytes)
            throw new Failure(`The data expands past ${Math.round(maxBytes / 1_000_000)} MB; it is not read (a decompression bomb, or a very large page)`);
        if (outLen + extra > out.length) {
            const bigger = new Uint8Array(Math.min(maxBytes, Math.max(out.length * 2, outLen + extra)));
            bigger.set(out.subarray(0, outLen));
            out = bigger;
        }
    };
    const codes = (lit, dist) => {
        for (;;) {
            const sym = decode(lit);
            if (sym < 256) {
                room(1);
                out[outLen++] = sym;
                continue;
            }
            if (sym === 256)
                return;
            const li = sym - 257;
            if (li >= 29)
                throw new Failure('The compressed data has an invalid length code');
            const length = LENGTH_BASE[li] + bits(LENGTH_EXTRA[li]);
            const di = decode(dist);
            if (di >= 30)
                throw new Failure('The compressed data has an invalid distance code');
            const distance = DIST_BASE[di] + bits(DIST_EXTRA[di]);
            if (distance > outLen)
                throw new Failure('The compressed data points before its own start');
            room(length);
            for (let k = 0; k < length; k++, outLen++)
                out[outLen] = out[outLen - distance];
        }
    };
    try {
        for (let blocks = 0;; blocks++) {
            if (blocks >= INFLATE_LIMITS.blocks)
                throw new Failure('The compressed data has too many blocks');
            const last = bits(1), type = bits(2);
            if (type === 0) {
                bitBuf = 0;
                bitCnt = 0; // a stored block starts on a byte boundary
                if (pos + 4 > input.length)
                    throw new Failure('The compressed data ends too soon (truncated)');
                const len = input[pos] | (input[pos + 1] << 8), check = input[pos + 2] | (input[pos + 3] << 8);
                if (len !== (~check & 0xffff))
                    throw new Failure('A stored block has a wrong length check');
                pos += 4;
                if (pos + len > input.length)
                    throw new Failure('The compressed data ends too soon (truncated)');
                room(len);
                out.set(input.subarray(pos, pos + len), outLen);
                outLen += len;
                pos += len;
            }
            else if (type === 1) {
                const [lit, dist] = fixedCodes();
                codes(lit, dist);
            }
            else if (type === 2) {
                const nlen = bits(5) + 257, ndist = bits(5) + 1, ncode = bits(4) + 4;
                if (nlen > 286 || ndist > 30)
                    throw new Failure('A dynamic block has too many codes');
                const lengths = new Uint8Array(320);
                for (let k = 0; k < ncode; k++)
                    lengths[CODE_LENGTH_ORDER[k]] = bits(3);
                const lenCode = build(lengths.subarray(0, 19), 19);
                if (!lenCode)
                    throw new Failure('A dynamic block has an invalid code-length code');
                const all = new Uint8Array(320);
                for (let k = 0; k < nlen + ndist;) {
                    const sym = decode(lenCode);
                    if (sym < 16) {
                        all[k++] = sym;
                        continue;
                    }
                    let repeat, value = 0;
                    if (sym === 16) {
                        if (k === 0)
                            throw new Failure('A dynamic block repeats a length that is not there');
                        value = all[k - 1];
                        repeat = 3 + bits(2);
                    }
                    else if (sym === 17)
                        repeat = 3 + bits(3);
                    else
                        repeat = 11 + bits(7);
                    if (k + repeat > nlen + ndist)
                        throw new Failure('A dynamic block has too many lengths');
                    while (repeat--)
                        all[k++] = value;
                }
                if (all[256] === 0)
                    throw new Failure('A dynamic block has no end-of-block code');
                const lit = build(all.subarray(0, nlen), nlen), dist = build(all.subarray(nlen, nlen + ndist), ndist);
                if (!lit || !dist)
                    throw new Failure('A dynamic block has an invalid code');
                codes(lit, dist);
            }
            else
                throw new Failure('The compressed data has an invalid block type');
            if (last)
                break;
        }
    }
    catch (error) {
        const message = error instanceof Failure ? error.message : 'The compressed data could not be read';
        return { bytes: out.slice(0, outLen), error: message };
    }
    return { bytes: out.slice(0, outLen) };
}
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
const B64_INDEX = (() => { const t = new Int8Array(128).fill(-1); for (let k = 0; k < 64; k++)
    t[B64.charCodeAt(k)] = k; t['-'.charCodeAt(0)] = 62; t['_'.charCodeAt(0)] = 63; return t; })();
/** Decode base64 (standard or URL-safe alphabet; whitespace and missing padding tolerated). Undefined for anything else. */
export function decodeBase64(text) {
    const out = new Uint8Array(Math.floor(text.length * 3 / 4) + 3);
    let n = 0, acc = 0, accBits = 0, padding = 0;
    for (let k = 0; k < text.length; k++) {
        const c = text.charCodeAt(k);
        if (c === 61) {
            padding++;
            continue;
        }
        if (c === 32 || c === 10 || c === 13 || c === 9)
            continue;
        const v = c < 128 ? B64_INDEX[c] : -1;
        if (v < 0 || padding)
            return undefined;
        acc = (acc << 6) | v;
        accBits += 6;
        if (accBits >= 8) {
            accBits -= 8;
            out[n++] = (acc >> accBits) & 255;
            acc &= (1 << accBits) - 1;
        }
    }
    return out.slice(0, n);
}
//# sourceMappingURL=inflate.js.map