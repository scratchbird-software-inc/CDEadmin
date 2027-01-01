import { bootComputeWorker } from '../../execution/src/worker-entry.js';
import { createCompletePack } from '../../profiles/src/index.js';
bootComputeWorker({
    versions: { api: '1.0', language: 'sbnd_v1.00', defaults: 'sbnd_v1.00', packs: {} },
    packs: [createCompletePack()],
});
//# sourceMappingURL=complete-worker-bootstrap.js.map