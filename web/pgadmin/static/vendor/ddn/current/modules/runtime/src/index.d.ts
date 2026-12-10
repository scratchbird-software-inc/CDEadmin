export { createRuntime, STANDARD_VERSIONS } from './runtime.js';
export { createCommandService, createNativeCommandPack, createCompleteCommandPack } from './commands.js';
export { registrations } from './registry.js';
import type { RuntimeOptions } from '@ddn/types';
export declare function createNativeRuntimeOptions(): RuntimeOptions;
export declare function createCompleteRuntimeOptions(): RuntimeOptions;
export { createSourceSet } from '../../verifier/src/text.js';
export declare const verifyText: (input: import("../../verifier/src/text.js").TextInput, options?: import("../../verifier/src/text.js").VerifyTextOptions) => Promise<import("@ddn/types").VerificationReport>;
