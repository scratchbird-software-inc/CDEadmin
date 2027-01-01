import './schema-native.js';
import { bootComputeWorker } from '../../execution/src/worker-entry.js';
import { loadedProfilePacks } from '../../profiles/src/family-packs.js';
bootComputeWorker({ versions: { api: '1.0', language: 'sbnd_v1.00', defaults: 'sbnd_v1.00', packs: {} }, packs: loadedProfilePacks() });
//# sourceMappingURL=modular-worker.js.map