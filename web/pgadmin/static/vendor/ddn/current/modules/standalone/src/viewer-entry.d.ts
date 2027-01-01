import { createSourceSet } from '../../runtime/src/native.js';
import { createRuntime, createNativeRuntimeOptions } from '../../runtime/src/native.js';
import { createViewer, getViewerHandle } from '../../viewer/src/native.js';
import { createVerifier } from '../../verifier/src/index.js';
export declare const api: {
    createSourceSet: typeof createSourceSet;
    verifyText: (input: import("../../verifier/src/text.js").TextInput, options?: import("../../verifier/src/text.js").VerifyTextOptions) => Promise<import("@sbn/types").VerificationReport>;
    createRuntime: typeof createRuntime;
    createNativeRuntimeOptions: typeof createNativeRuntimeOptions;
    createBrowserRuntimeOptions: () => import("@sbn/types").RuntimeOptions;
    createViewer: typeof createViewer;
    createVerifier: typeof createVerifier;
    getViewerHandle: typeof getViewerHandle;
};
