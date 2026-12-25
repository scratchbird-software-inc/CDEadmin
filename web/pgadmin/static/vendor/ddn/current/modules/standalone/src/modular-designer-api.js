import { createDesigner as createNativeDesigner } from '../../designer/src/index.js';
import { createModularCommandPack, createCommandService } from '../../runtime/src/commands.js';
import { createViewer, getViewerHandle } from './modular-viewer.js';
import { createModularRuntime as createRuntime } from './modular-runtime.js';
import { createModularRuntimeOptions } from './modular-loading.js';
import { createModularVerifier as createVerifier } from './modular-verifier.js';
import { withBrowserExecutor } from './browser-options.js';
import { installModularWorkerFactory } from './modular-loading.js';
installModularWorkerFactory();
// API stability (see docs/DDN/MODULAR-DISTRIBUTION.md): createViewer, createRuntime, createBrowserRuntimeOptions, createSourceSet and verifyText are @stable;
// the designer, the command service and the converters are @experimental; getViewerHandle is @internal.
export const createBrowserRuntimeOptions = () => { const options = createModularRuntimeOptions(); return withBrowserExecutor({ ...options, packs: [...options.packs, createModularCommandPack()] }); };
export const createDesigner = (viewer, options) => {
    const runtime = getViewerHandle(viewer).runtime;
    if (!runtime.registry.describe().some(pack => pack.id.endsWith('-commands')))
        runtime.registry.install(createModularCommandPack());
    return createNativeDesigner(viewer, options);
};
export { createRuntime, createModularRuntimeOptions, createCommandService, createViewer, getViewerHandle, createVerifier };
export { verifySourcesWithModel } from '../../verifier/src/index.js';
// The one-call check, with the profiles this edition loads as needed.
export { createSourceSet } from '../../verifier/src/text.js';
import { verifyTextWith } from '../../verifier/src/text.js';
import { createModularVerifier as createTextVerifier } from './modular-verifier.js';
// A fresh modular verifier each call, so profiles loaded since the last call are used.
export const verifyText = (input, options) => verifyTextWith(() => createTextVerifier())(input, options);
// Converters into DDN: an optional pack, loaded on first use.
export { fromMermaid, fromDot, fromPlantUml, fromStructurizr, fromBpmn, fromGraphMl, fromDrawio } from './converter-pack.js';
//# sourceMappingURL=modular-designer-api.js.map