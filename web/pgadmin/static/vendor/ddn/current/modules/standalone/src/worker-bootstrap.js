import { bootComputeWorker } from '../../execution/src/worker-entry.js';
import { createNativePack } from '../../profiles/src/native.js';
bootComputeWorker({
    versions: { api: '1.0', language: 'sbnd_v1.00', defaults: 'sbnd_v1.00', packs: {} },
    packs: [createNativePack()],
});
//# sourceMappingURL=worker-bootstrap.js.map