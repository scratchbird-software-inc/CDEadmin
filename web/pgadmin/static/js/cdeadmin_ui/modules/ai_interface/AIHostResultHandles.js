/////////////////////////////////////////////////////////////
// CDEadmin AI result handles, host-backed: the result stays in the host; the page asks for a descriptor, a slice or statistics.
/////////////////////////////////////////////////////////////

import {immutable} from '../../platform/serviceUtils';

export class AIHostResultHandles {
  constructor({host}={}) {
    if(!host || typeof host.resultSlice !== 'function') throw new TypeError(
      'The host result handles require the AI host client.');
    this.host = host;
  }
  async descriptor(handleId) { return immutable(await this.host.resultDescriptor(handleId)); }
  async slice(handleId, {offset=0, limit=100}={}) {
    return immutable(await this.host.resultSlice(handleId, {offset, limit}));
  }
  async statistics(handleId, fields) { return immutable(await this.host.resultStatistics(handleId, fields)); }
  async revoke(handleId) { return Boolean((await this.host.revokeResult(handleId))?.revoked); }
}
