/** Lean read-only runtime entry. Editing commands and optional profiles load separately. */
export { createRuntime, STANDARD_VERSIONS } from './runtime.js';
export { registrations } from './registry.js';
import type { RuntimeOptions } from '../../types/src/core.js';
export declare function createNativeRuntimeOptions(): RuntimeOptions;
export { createSourceSet } from '../../verifier/src/text.js';
export declare const verifyText: (input: import("../../verifier/src/text.js").TextInput, options?: import("../../verifier/src/text.js").VerifyTextOptions) => Promise<import("@ddn/types").VerificationReport>;
