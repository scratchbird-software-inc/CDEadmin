import { createSourceSet } from '../../runtime/src/native.js';
import { createVerifier } from '../../verifier/src/index.js';
import type { RuntimeOptions } from '@ddn/types';
export declare const api: {
    createSourceSet: typeof createSourceSet;
    verifyText: (input: import("../../verifier/src/text.js").TextInput, options?: import("../../verifier/src/text.js").VerifyTextOptions) => Promise<import("@ddn/types").VerificationReport>;
    createVerifier: typeof createVerifier;
    createNativeRuntimeOptions: () => RuntimeOptions;
};
