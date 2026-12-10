/////////////////////////////////////////////////////////////
// CDC Designer over the host: what change log each connected server offers and whether the account may read it. Nothing is created or
// streamed: every operation that would is refused with the reason.
/////////////////////////////////////////////////////////////

export function cdcAdapter(host, provider) {
  const read = new Map();                       // source canonical name -> the last reading
  const discover = async (reference) => {
    const found = await host.post('cdc/discover', {side:
      {sid: reference.sid, database_target_id: reference.databaseTargetId}});
    read.set(reference.canonical, found);
    return found;
  };
  const last = (reference) => read.get(reference.canonical) ?? discover(reference);
  const result = (found, value, extra={}) => ({supportState: found.supportState, providerVersion: found.providerVersion,
    warnings: found.warnings, limitations: found.limitations, nativeMechanisms: found.mechanisms,
    evidence: {observedAt: found.observedAt}, nativeDetails: found.details, readCapabilities: ['cdc.view'], writeCapabilities: [],
    discoveryCapabilities: ['cdc.discovery'], versionConstraints: [], value, ...extra});
  const refused = (what) => async () => ({supportState: 'unsupported', providerVersion: provider, warnings: [], evidence: {},
    nativeDetails: {}, readCapabilities: [], writeCapabilities: [], discoveryCapabilities: [], nativeMechanisms: [], versionConstraints: [],
    limitations: [`${what} is not built: CDC Designer only reads what a server offers.`], value: null});

  return {
    async getCapabilities(reference) { return result(await discover(reference), null); },
    async listCaptureMechanisms(reference) {
      const found = await last(reference);
      return result(found, found.mechanisms);
    },
    async validateCapturePrivileges(source) {
      const found = await last(source.resourceRef);
      const missing = found.missing.length ? [`This account lacks: ${found.missing.join(', ')}.`] : [];
      return result(found, {valid: found.privileged === true, missing: found.missing}, {warnings: [...found.warnings, ...missing]});
    },
    async resolveStartPosition(source) {
      const found = await last(source.resourceRef);
      return result(found, found.position);
    },
    validateSink: refused('Checking a sink'),
    provision: refused('Provisioning'),
    snapshot: refused('Taking a snapshot'),
    stream: refused('Streaming'),
    controlRun: refused('Controlling a run'),
    readCheckpoint: refused('Reading a checkpoint'),
    validateSchemaChange: refused('Checking a schema change'),
    inspectEvents: refused('Reading events'),
    replay: refused('Replay'),
  };
}
