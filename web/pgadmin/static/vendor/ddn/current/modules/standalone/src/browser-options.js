import { createComputeExecutor } from '../../execution/src/compute.js';
import { createWorkerExecutor } from '../../execution/src/worker-host.js';
/** Inline HTML supplies a trusted Blob worker; CSP-denied hosts use identical local handlers. */
export function withBrowserExecutor(options) {
    const host = globalThis;
    const executor = createWorkerExecutor({
        createWorker: () => {
            if (!host.__sbnCreateWorker)
                throw new Error('No local worker factory supplied');
            return host.__sbnCreateWorker(options);
        },
        fallback: createComputeExecutor(options),
    });
    return { ...options, executor };
}
//# sourceMappingURL=browser-options.js.map