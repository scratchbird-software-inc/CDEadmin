export { createViewer, getViewerHandle } from './modular-viewer.js';
export { createModularRuntime as createRuntime } from './modular-runtime.js';
export { createModularRuntimeOptions, createModularBrowserOptions as createBrowserRuntimeOptions } from './modular-loading.js';
export { createModularVerifier as createVerifier } from './modular-verifier.js';
export { verifySourcesWithModel } from '../../verifier/src/index.js';
export { createSourceSet } from '../../verifier/src/text.js';
import type { TextInput, VerifyTextOptions } from '../../verifier/src/text.js';
export declare const verifyText: (input: TextInput, options?: VerifyTextOptions) => Promise<import("@ddn/types").VerificationReport>;
