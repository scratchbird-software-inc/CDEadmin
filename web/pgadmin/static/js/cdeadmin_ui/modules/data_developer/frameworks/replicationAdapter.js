/////////////////////////////////////////////////////////////
// Replication Topology over the host: read-only discovery of one connected server. Positions and lag come from that same reading,
// so a topology is shown as it was at one moment. No command is built: failover and link control are refused with the reason.
/////////////////////////////////////////////////////////////

const READ = Object.freeze({readCapabilities: ['replication.view'], writeCapabilities: [],
  discoveryCapabilities: ['replication.discovery'], versionConstraints: []});

function result(found, value) {
  return {supportState: found.supportState, providerVersion: found.providerVersion, warnings: found.warnings,
    limitations: found.limitations, nativeMechanisms: found.mechanisms, evidence: {observedAt: found.observedAt},
    nativeDetails: {}, ...READ, value};
}

function refused(provider, what) {
  return {...result({supportState: 'unsupported', providerVersion: provider, warnings: [], mechanisms: [], observedAt: null,
    limitations: [`${what} is not built: Replication Topology only reads.`]}, null)};
}

function participantReference(scopeRef, id) {
  return {...scopeRef, canonical: `${scopeRef.canonical}:${id}`};
}

export function replicationAdapter(host, provider) {
  const read = new Map();                       // scope canonical name -> the last reading
  const discover = async (scopeRef) => {
    const found = await host.post('replication/discover', {side:
      {sid: scopeRef.sid, database_target_id: scopeRef.databaseTargetId, label: scopeRef.label}});
    read.set(scopeRef.canonical, found);
    return found;
  };
  const last = (scopeRef) => read.get(scopeRef.canonical) ?? discover(scopeRef);

  return {
    async getCapabilities(scopeRef) { return result(await discover(scopeRef), null); },
    async discoverTopology({scopeRef, topologyId}) {
      const found = await last(scopeRef);
      return result(found, {id: topologyId, name: scopeRef.label ?? scopeRef.canonical, scopeRef, providerId: provider,
        revision: found.observedAt,
        participants: found.participants.map((item) => ({...item, resourceRef: participantReference(scopeRef, item.id), position: null})),
        groups: [], links: found.links, lagSamples: [], conflictPolicy: {}, healthPolicy: {}, events: [],
        nativeDetails: {replicationSlots: found.slots}});
    },
    async readReplicationPosition({topology, participant}) {
      const found = await last(topology.scopeRef);
      return result(found, found.participants.find((item) => item.id === participant.id)?.position ?? null);
    },
    async calculateOrReadLag({topology, link}) {
      const found = await last(topology.scopeRef);
      return result(found, found.lagSamples.find((item) => item.linkId === link.id) ?? null);
    },
    async validateFailover() { return refused(provider, 'Failover validation'); },
    async prepareReplicationCommand() { return refused(provider, 'Preparing a replication command'); },
    async executePreparedCommand() { return refused(provider, 'Running a replication command'); },
  };
}
