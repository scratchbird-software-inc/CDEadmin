/** Lean read-only runtime entry. Editing commands and optional profiles load separately. */
export { createRuntime, STANDARD_VERSIONS } from './runtime.js';
export { registrations } from './registry.js';
import { createNativePack } from '../../profiles/src/native.js';
import { STANDARD_VERSIONS } from './runtime.js';
export function createNativeRuntimeOptions() {
    return { versions: STANDARD_VERSIONS, packs: [createNativePack()] };
}
// Item 1.10: the one-call check with the native profile pack.
export { createSourceSet } from '../../verifier/src/text.js';
import { verifyTextWith } from '../../verifier/src/text.js';
import { createVerifier } from '../../verifier/src/index.js';
export const verifyText = verifyTextWith(() => createVerifier(createNativeRuntimeOptions()));
//# sourceMappingURL=native.js.map