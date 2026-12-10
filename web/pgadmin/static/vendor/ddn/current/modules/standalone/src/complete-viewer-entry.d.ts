import { createSourceSet } from '../../runtime/src/index.js';
import { analyzeProfile } from '../../profiles/src/index.js';
import { createCompletePresentationPack } from '../../presentation/src/pack.js';
import { createRuntime, createCompleteRuntimeOptions } from '../../runtime/src/index.js';
import { createViewer, getViewerHandle } from '../../viewer/src/index.js';
import { createVerifier } from '../../verifier/src/index.js';
export declare const api: {
    createSourceSet: typeof createSourceSet;
    verifyText: (input: import("../../verifier/src/text.js").TextInput, options?: import("../../verifier/src/text.js").VerifyTextOptions) => Promise<import("@ddn/types").VerificationReport>;
    analyzeProfile: typeof analyzeProfile;
    createCompletePresentationPack: typeof createCompletePresentationPack;
    createRuntime: typeof createRuntime;
    createCompleteRuntimeOptions: typeof createCompleteRuntimeOptions;
    createBrowserRuntimeOptions: () => import("@ddn/types").RuntimeOptions;
    createViewer: typeof createViewer;
    createVerifier: typeof createVerifier;
    getViewerHandle: typeof getViewerHandle;
};
