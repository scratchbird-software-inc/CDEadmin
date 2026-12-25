// API stability (see docs/DDN/MODULAR-DISTRIBUTION.md): createSourceSet and verifyText are @stable; the rest of this entry is @experimental.
export { createModularRuntimeOptions, createModularBrowserOptions as createBrowserRuntimeOptions } from './modular-loading.js';
export { createModularVerifier as createVerifier } from './modular-verifier.js';
export { verifySourcesWithModel } from '../../verifier/src/index.js';
import { installModularWorkerFactory } from './modular-loading.js';
installModularWorkerFactory();
// The one-call check, with the profiles this edition loads as needed.
export { createSourceSet } from '../../verifier/src/text.js';
import { verifyTextWith } from '../../verifier/src/text.js';
import { createModularVerifier as createTextVerifier } from './modular-verifier.js';
// A fresh modular verifier each call, so profiles loaded since the last call are used.
export const verifyText = (input, options) => verifyTextWith(() => createTextVerifier())(input, options);
//# sourceMappingURL=modular-verifier-api.js.map