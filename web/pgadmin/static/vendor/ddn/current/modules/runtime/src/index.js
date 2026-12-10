export { createRuntime, STANDARD_VERSIONS } from './runtime.js';
export { createCommandService, createNativeCommandPack, createCompleteCommandPack } from './commands.js';
export { registrations } from './registry.js';
import { createNativePack, createCompletePack } from '../../profiles/src/index.js';
import { STANDARD_VERSIONS } from './runtime.js';
import { createNativeCommandPack, createCompleteCommandPack } from './commands.js';
export function createNativeRuntimeOptions() {
    return { versions: STANDARD_VERSIONS, packs: [createNativePack(), createNativeCommandPack()] };
}
export function createCompleteRuntimeOptions() {
    return { versions: STANDARD_VERSIONS, packs: [createCompletePack(), createCompleteCommandPack()] };
}
// Item 1.10: the one-call check, with the complete profile pack by default.
export { createSourceSet } from '../../verifier/src/text.js';
import { verifyTextWith } from '../../verifier/src/text.js';
import { createVerifier } from '../../verifier/src/index.js';
export const verifyText = verifyTextWith(() => createVerifier({ versions: STANDARD_VERSIONS, packs: [createCompletePack()] }));
//# sourceMappingURL=index.js.map