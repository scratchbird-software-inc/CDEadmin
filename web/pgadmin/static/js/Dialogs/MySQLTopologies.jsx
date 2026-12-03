import {useCallback,useEffect,useRef,useState} from 'react';
import PropTypes from 'prop-types';
import {Alert,Box,Button,Checkbox,FormControlLabel,MenuItem,TextField} from '@mui/material';
import FormReference from '../cdeadmin_ui/navigation/FormReference';
import UnifiedDataGrid from '../cdeadmin_ui/data/UnifiedDataGrid';
import GridNavigation from '../cdeadmin_ui/data/GridNavigation';
import {Stack} from '../cdeadmin_ui';
import StructuredPayloadCard, {KeyValueJsonEditor} from '../cdeadmin_ui/modules/StructuredPayloadCard';
import {StructuredField} from 'sources/cdeadmin_ui/primitives/StructuredField';

function parseJsonArray(text) {
  try {
    const parsed=JSON.parse(text);
    return Array.isArray(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

const ACTIVE=new Set(['dispatching','active','cancel_requested']);
function example(operation,member) {
  return JSON.stringify(operation.arguments.filter(value=>!value.endsWith('?')).map(value=> {
    const kind=value.replace(/\?$/,'');
    if(kind==='options')return {};
    if(kind==='document')return {};
    if(kind==='account')return {user:'account_name',host:'%'};
    if(kind==='sql')return 'SELECT @@server_uuid AS server_uuid';
    if(kind==='instances')return 'all';
    if(operation.context==='cluster_set' && operation.method==='set_option') {
      if(kind==='option')return 'replicationAllowedHost';
      if(kind==='value')return '%';
    }
    if(kind==='destinations')return ['round-robin(Primary)'];
    if(kind==='match')return operation.method==='add_route' ? '$.session.targetPort = $.router.port.ro' : '$.server.memberRole = SECONDARY';
    if(kind==='instance')return member ? {server_id:member.server_id} : null;
    if(kind==='value')return operation.method==='set_route_option' ? true : operation.method==='set_destination_option' ? '$.server.memberRole = SECONDARY' : operation.method==='set_routing_option' ? 0 : null;
    if(kind==='option')return operation.method==='set_route_option' ? 'enabled' : operation.method==='set_destination_option' ? 'match' : operation.method==='set_routing_option' ? 'stats_updates_frequency' : 'tag:label';
    return value.endsWith('?') ? null : 'name';
  }),null,2);
}

export default function MySQLTopologies({post:basePost}) {
  const [execution,setExecution]=useState(null);
  const post=useCallback(body=>basePost(execution ? {...body,request:{...body.request,execution_server_id:execution.server_id}} : body),[basePost,execution]);
  useEffect(()=>{setExecution(null);},[basePost]);
  const [catalog,setCatalog]=useState(null),[operationId,setOperationId]=useState('instance.check_configuration');
  const [argumentsText,setArgumentsText]=useState('[{}]'),[contextName,setContextName]=useState(''),[contextOptions,setContextOptions]=useState('{}');
  const [advertised,setAdvertised]=useState(false),[timeout,setTimeout]=useState('3600');
  const [witnessIds,setWitnessIds]=useState([]);
  const [guidelineName,setGuidelineName]=useState('');
  const [accountPasswordEnabled,setAccountPasswordEnabled]=useState(false),[accountPassword,setAccountPassword]=useState(''),[accountSecretReady,setAccountSecretReady]=useState(false);
  const [seed,setSeed]=useState(null),[confirmation,setConfirmation]=useState(''),[members,setMembers]=useState(null),[member,setMember]=useState(null);
  const [review,setReview]=useState(null),[receipt,setReceipt]=useState(null),[jobs,setJobs]=useState(null),[observation,setObservation]=useState(null);
  const [busy,setBusy]=useState(false),[error,setError]=useState('');const generation=useRef(0),inputVersion=useRef(0);
  const operation=catalog?.operations.find(value=>value.id===operationId);
  const recovery=receipt?.reconciliation?.server_recovery_quiescence;
  let exported,exportRedacted,fanoutSummary;
  try {
    const result=JSON.parse(receipt?.result?.control?.result_json || 'null');
    exported=result?.guideline_export_json;exportRedacted=result?.guideline_export_redacted;
    if(receipt?.options?.operation?.endsWith('.execute') && Array.isArray(result))fanoutSummary={
      instances:result.length,errors:result.filter(value=>value?.error).length,
      dryRuns:result.filter(value=>value?.warnings?.includes('dry run execution')).length,
    };
  } catch { /* Keep the original native result visible. */ }
  useEffect(()=> {
    generation.current++;setCatalog(null);setSeed(null);setMembers(null);setMember(null);setReview(null);setReceipt(null);setJobs(null);setObservation(null);setBusy(false);setError('');
    setOperationId('instance.check_configuration');setArgumentsText('[{}]');setContextName('');setContextOptions('{}');setAdvertised(false);setTimeout('3600');setConfirmation('');
    setWitnessIds([]);
    setGuidelineName('');
    setAccountPasswordEnabled(false);setAccountPassword('');setAccountSecretReady(false);
    return ()=>{generation.current++;};
  },[post]);
  const run=async(action,request,accept)=> {
    const token=generation.current;setBusy(true);setError('');
    try {const result=await post({action:'mysql_topology_'+action,request});if(token===generation.current)accept(result);}
    catch(failure) {if(token===generation.current)setError(failure.response?.data?.errormsg || failure.message || 'Native topology request failed');}
    finally {if(token===generation.current)setBusy(false);}
  };
  useEffect(()=> {
    if(!ACTIVE.has(receipt?.state))return;
    const token=generation.current;let pending=false,live=true;
    const timer=setInterval(async()=> {
      if(pending)return;pending=true;
      try {const result=await post({action:'mysql_topology_status',request:{job_id:receipt.job_id}});if(live && token===generation.current)setReceipt(result);}
      catch(failure) {if(live && token===generation.current)setError(failure.response?.data?.errormsg || failure.message || 'Native topology status unavailable');}
      finally {pending=false;}
    },1500);
    return ()=>{live=false;clearInterval(timer);};
  },[receipt?.job_id,receipt?.state,post]);
  const selected=()=>({operation:operationId,arguments_json:argumentsText,context_name:contextName,
    context_options_json:contextOptions,use_advertised_endpoint:advertised,
    ...(operation?.guideline ? {guideline_name:guidelineName} : {}),
    ...(operation?.account || operation?.bootstrap ? {account_password_mode:accountPasswordEnabled ? 'set' : 'preserve'} : {}),
    witness_server_ids:witnessIds,
    timeout_seconds:timeout.trim()==='null' ? null : Number(timeout),
    target_confirmation:operation?.read_only ? seed?.identity.server_uuid : confirmation});
  const loadJobs=offset=>run('list',{offset,limit:25},setJobs);
  const loadMembers=offset=>run('members',{offset,limit:25},setMembers);
  const invalidate=()=>{inputVersion.current++;setReview(null);};
  const parsedArgs=parseJsonArray(argumentsText);
  const updatePositionalArg=(idx,nextVal)=> {
    const base=parsedArgs ? [...parsedArgs] : [];
    while(base.length<=idx)base.push(null);
    base[idx]=nextVal;
    setArgumentsText(JSON.stringify(base,null,2));
    invalidate();
    if(operation?.account || operation?.bootstrap){setAccountPassword('');setAccountSecretReady(false);}
  };
  return <Box sx={{p:2}}>
    <FormReference formKey="mysql-topologies" />
    <Alert severity="info">Manage native MySQL instance configuration, InnoDB Cluster, ReplicaSet, ClusterSet, Router metadata and routing guidelines. Native utility replies and current topology observations are separate from workload readiness. Closing this view does not cancel a job.</Alert>
    {error && <Alert severity="error">{error}</Alert>}
    {execution && <Alert severity="info">Native execution registration: {execution.name} (ID {execution.server_id}). Reviews and original job controls use this registration.
      <Button disabled={busy} onClick={()=>setExecution(null)}>Use original topology registration</Button></Alert>}
    <Button disabled={busy} onClick={()=>run('catalog',{},setCatalog)}>Load native topology methods</Button>
    <Button disabled={busy} onClick={()=>run('inspect',{},value=>{setSeed(value);setReview(null);})}>Inspect topology seed</Button>
    {seed && <Box sx={{my:1}}><StructuredPayloadCard title="Inspected topology seed" value={seed} rawAriaLabel="Native topology seed" /></Box>}
    {catalog && <TextField select fullWidth label="Native topology method" value={operationId} disabled={busy} onChange={event=> {
      const value=catalog.operations.find(item=>item.id===event.target.value);setOperationId(value.id);setArgumentsText(example(value,member));setContextOptions('{}');invalidate();
      setAccountPasswordEnabled(false);setAccountPassword('');setAccountSecretReady(false);
    }}>{catalog.operations.map(value=><MenuItem key={value.id} value={value.id}>{value.id}</MenuItem>)}</TextField>}
    {operation && <Alert severity="info">Native arguments: {operation.arguments.join(', ') || 'none'}. Instance arguments use registered references such as {'{"server_id":4}'}. Optional arguments have a ? suffix.</Alert>}
    {operation?.option_names && <Alert severity="info">Native option names: {operation.option_names.join(', ')}. Router tags are managed through native routing options.</Alert>}
    <Button disabled={busy} onClick={()=>loadMembers(0)}>Load registered topology instances</Button>
    {members && <>
      <UnifiedDataGrid
        gridRole="table"
        ariaLabel="Registered topology instances"
        rows={(members.instances || []).map(row => ({
          id: String(row.server_id),
          server_id: row.server_id,
          name: row.name,
          _raw: row,
        }))}
        columns={[
          {key: 'server_id', name: 'ID'},
          {key: 'name', name: 'Instance'},
          {
            key: '_use',
            name: 'Use',
            render: (_val, r) => <>
              <Button disabled={busy} onClick={()=>{setMember(r._raw);setReview(null);}}>Select topology instance {r._raw.name}</Button>
              <Button disabled={busy} onClick={()=>setExecution(r._raw)}>Use execution registration {r._raw.name}</Button>
            </>,
          },
          {
            key: '_obs',
            name: 'Recovery observation',
            render: (_val, r) => <Checkbox disabled={busy} inputProps={{'aria-label':'Observe recovery member '+r._raw.name}} checked={witnessIds.includes(r._raw.server_id)} onChange={event=>{setWitnessIds(current=>event.target.checked ? [...current,r._raw.server_id] : current.filter(value=>value!==r._raw.server_id));setReview(null);}} />,
          },
        ]}
        compact
        searchable={false}
        exportable={false}
      />
      <GridNavigation
        busy={busy}
        page={Math.floor((members.offset || 0) / 25)}
        pages={Math.max(1, Math.ceil((members.total || 0) / 25))}
        endKnown
        canNext={(members.offset || 0) + 25 < (members.total || 0)}
        onFirst={() => loadMembers(0)}
        onPrevious={() => loadMembers(Math.max(0, (members.offset || 0) - 25))}
        onNext={() => loadMembers((members.offset || 0) + 25)}
        onLast={() => loadMembers(Math.max(0, (Math.ceil((members.total || 0) / 25) - 1) * 25))}
      />
    </>}
    {member && <Button disabled={busy || !operation} onClick={()=>{setArgumentsText(example(operation,member));setReview(null);}}>Reset arguments for {member.name}</Button>}
    <Alert severity="info">For native SQL fanout or clone recovery, select every known member for recovery observations before review. Missing native ownership or unavailable observations keep uncertain targets protected.</Alert>
    <Box sx={{my:1.5,p:1.5,border:'1px solid var(--sr-border, rgba(128,128,128,0.22))',borderRadius:1.5}}>
      <Stack gap={1.25}>
        {(operation?.arguments || ['options']).map((argSpec,idx)=> {
          const kind=argSpec.replace(/\?$/,'');
          const currentVal=parsedArgs?.[idx];
          if(['options','document'].includes(kind) || (currentVal && typeof currentVal==='object' && !Array.isArray(currentVal))) {
            return <KeyValueJsonEditor
              key={`${idx}-${argSpec}`}
              title={`Argument ${idx + 1}: ${argSpec}`}
              disabled={busy || !parsedArgs}
              valueJson={currentVal && typeof currentVal==='object' && !Array.isArray(currentVal) ? JSON.stringify(currentVal,null,2) : '{}'}
              onChangeJson={nextJson=>{try{updatePositionalArg(idx,JSON.parse(nextJson));}catch{/* ignore */}}}
            />;
          }
          return <TextField
            key={`${idx}-${argSpec}`}
            size="small"
            fullWidth
            disabled={busy || !parsedArgs}
            label={`Argument ${idx + 1}: ${argSpec}`}
            value={currentVal===undefined || currentVal===null ? '' : typeof currentVal==='string' ? currentVal : JSON.stringify(currentVal)}
            onChange={e=> {
              const raw=e.target.value;
              if(raw==='true')updatePositionalArg(idx,true);
              else if(raw==='false')updatePositionalArg(idx,false);
              else if(/^-?\d+$/.test(raw.trim()))updatePositionalArg(idx,Number(raw.trim()));
              else updatePositionalArg(idx,raw);
            }}
          />;
        })}
        {operation?.context==='cluster' && <KeyValueJsonEditor
          title="Cluster context options"
          disabled={busy}
          valueJson={contextOptions}
          onChangeJson={nextJson=>{setContextOptions(nextJson);invalidate();}}
        />}
        <Box component="details">
          <summary style={{cursor:'pointer',fontSize:12,opacity:0.8}}>Advanced JSON overrides</summary>
          <Stack gap={1} style={{marginTop:8}}>
            <StructuredField fullWidth multiline minRows={4} label="Native topology arguments" shape="list" value={argumentsText} disabled={busy}
              helperText={'Native arguments: '+(operation?.arguments.join(', ') || 'none')+'. Optional arguments end in ?. Edit names for the selected native objects; integer digits are preserved.'}
              onChange={event=>{setArgumentsText(event.target.value);invalidate();if(operation?.account || operation?.bootstrap){setAccountPassword('');setAccountSecretReady(false);}}} />
            <StructuredField fullWidth label="Native Cluster context options" value={contextOptions} disabled={busy || operation?.context!=='cluster'} onChange={event=>{setContextOptions(event.target.value);invalidate();}} />
          </Stack>
        </Box>
      </Stack>
    </Box>
    {(operation?.account || operation?.bootstrap) && <>
      {operation?.bootstrap ? <Alert severity="info">For a standalone instance, supply clusterAdmin in the native configuration options to create or validate a bootstrap administrator. Native MySQL rejects this option on an existing Cluster or ReplicaSet member. Native clusterAdminPassword is supplied separately at dispatch when creating an account. An existing account retains its password and must already have the required native privileges. Certificate and expiration options retain native behavior.</Alert> : <Alert severity="info">Select the current writable native primary registration. From a secondary seed, load registered topology instances and select the primary as the execution registration, then inspect its seed before review. Native account setup creates an account or adds the required native grants to an existing account. Supply native update, dryRun, certificate and expiration options in the argument array. Password values are supplied separately when starting the reviewed job.</Alert>}
      <FormControlLabel control={<Checkbox disabled={busy} checked={accountPasswordEnabled} onChange={event=> {
        setAccountPasswordEnabled(event.target.checked);setAccountSecretReady(event.target.checked);setAccountPassword('');invalidate();
      }} />} label="Set account password at dispatch" />
      {accountPasswordEnabled && <TextField fullWidth type="password" autoComplete="new-password" label="Native account password" value={accountPassword} disabled={busy}
        helperText="An empty value sets an empty native password. The password is cleared after dispatch and is excluded from saved reviews."
        onChange={event=>{setAccountPassword(event.target.value);setAccountSecretReady(true);}} />}
    </>}
    {operation?.fanout && <Alert severity="info">Native SQL fanout uses independent member sessions. Select a native keyword (all, primary, secondaries, read-replicas) or an array of registered instance references. Native context rules determine supported keywords. Options retain native exclude, dryRun and timeout behavior. Inspect every member result for SQL errors or unreachable instances.</Alert>}
    <TextField fullWidth label="Native cluster context name (optional)" value={contextName} disabled={busy} onChange={event=>{setContextName(event.target.value);invalidate();}} />
    {operation?.guideline && <TextField fullWidth label="Native routing guideline name (empty selects active guideline)" value={guidelineName} disabled={busy} onChange={event=>{setGuidelineName(event.target.value);invalidate();}} />}
    {operationId.endsWith('.import_routing_guideline') && <Button component="label" disabled={busy}>Read routing guideline JSON file<input hidden type="file" accept="application/json,.json" aria-label="Routing guideline JSON file" onChange={async event=> {
      const file=event.target.files?.[0],token=generation.current,version=++inputVersion.current;event.target.value='';
      if(!file)return;
      setReview(null);
      try {
        if(file.size>1024*1024)throw new Error('Select a routing guideline JSON file no larger than 1 MiB');
        let text;
        try {text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());}
        catch {throw new Error('The routing guideline file must contain valid UTF-8; its bytes were not replaced or imported');}
        if(token===generation.current && version===inputVersion.current){setArgumentsText('['+text+',{}]');setReview(null);setError('');}
      } catch(failure) {if(token===generation.current && version===inputVersion.current)setError(failure.message);}
    }} /></Button>}
    <FormControlLabel control={<Checkbox checked={advertised} disabled={busy} onChange={event=>{setAdvertised(event.target.checked);invalidate();}} />} label="Use server-advertised addresses for native utilities" />
    <TextField fullWidth label="Native topology runtime seconds or null" value={timeout} disabled={busy} onChange={event=>{setTimeout(event.target.value);invalidate();}} />
    {operation?.read_only ? <Button disabled={busy || !seed} onClick={()=>run('inspect_native',{options:selected()},value=>{setReceipt(value);setReview(null);setObservation(null);})}>Run native topology inspection</Button> : <>
      <TextField fullWidth label="Confirm topology seed UUID" value={confirmation} disabled={busy} onChange={event=>{setConfirmation(event.target.value);invalidate();}} />
      <Button disabled={busy || !seed || confirmation!==seed.identity.server_uuid || !operation} onClick={()=>run('review',{options:selected()},value=>{setReview(value);setReceipt(null);setObservation(null);})}>Review native topology change</Button>
    </>}
    {review && <Box sx={{my:1}}>
      {review.warnings.map(warning=><Alert severity="warning" key={warning}>{warning}</Alert>)}
      <StructuredPayloadCard
        title="Reviewed topology plan"
        value={{
          target:review.target,
          selected_instances:review.selected_instances,
          options:review.options,
          execution_host:review.execution_host,
          ...(review.reviewed_seed?.account_state ? {account:{identity:review.reviewed_seed.account_state.account,exists:review.reviewed_seed.account_state.exists,native_grants:review.reviewed_seed.account_state.native_grants,scope:review.reviewed_seed.account_state.scope}} : {}),
        }}
        rawAriaLabel="Native topology review"
      />
      <Button disabled={busy || review.state!=='reviewed' || review.options?.account_password_mode==='set' && !accountSecretReady} onClick={()=>run('start',{
        job_id:review.job_id,review_digest:review.review_digest,confirmed:true,
        ...(review.options?.account_password_mode==='set' ? {account_secret:{password:accountPassword}} : {}),
      },value=>{setReceipt(value);setReview(current=>({...current,state:value.state}));setAccountPassword('');setAccountSecretReady(false);})}>Confirm and start native topology change</Button>
    </Box>}
    <Button disabled={busy} onClick={()=>loadJobs(0)}>Load native topology jobs</Button>
    {jobs && <>
      <UnifiedDataGrid
        gridRole="table"
        ariaLabel="Native topology jobs"
        rows={(jobs.jobs || []).map(row => ({
          id: row.job_id,
          job_id: row.job_id,
          operation: row.options.operation,
          state: row.state,
          _raw: row,
        }))}
        columns={[
          {key: 'job_id', name: 'Job'},
          {key: 'operation', name: 'Method'},
          {key: 'state', name: 'State'},
          {
            key: '_inspect',
            name: 'Inspect',
            render: (_val, r) => <Button disabled={busy} onClick={()=>run('status',{job_id:r._raw.job_id},value=>{setReceipt(value);setObservation(null);})}>Inspect topology job {r._raw.job_id}</Button>,
          },
        ]}
        compact
        searchable={false}
        exportable={false}
      />
      <GridNavigation
        busy={busy}
        page={Math.floor((jobs.offset || 0) / 25)}
        pages={Math.max(1, Math.ceil((jobs.total || 0) / 25))}
        endKnown
        canNext={(jobs.offset || 0) + 25 < (jobs.total || 0)}
        onFirst={() => loadJobs(0)}
        onPrevious={() => loadJobs(Math.max(0, (jobs.offset || 0) - 25))}
        onNext={() => loadJobs((jobs.offset || 0) + 25)}
        onLast={() => loadJobs(Math.max(0, (Math.ceil((jobs.total || 0) / 25) - 1) * 25))}
      />
    </>}
    {receipt && <Box>
      <Alert severity={receipt.native_operation_outcome==='unknown' ? 'warning' : 'info'}>Native topology job {receipt.job_id}: {receipt.state}. Original operation outcome: {receipt.native_operation_outcome}. Workload readiness is unverified.</Alert>
      {receipt.target_state_acknowledged_at && <Alert severity="info">Observed target state acknowledged. The original operation outcome remains {receipt.native_operation_outcome}.</Alert>}
      {receipt.native_error && <Alert severity="error">Native topology error {receipt.native_error.code ?? ''}: {receipt.native_error.message}</Alert>}
      {fanoutSummary && <Alert severity={fanoutSummary.errors ? 'warning' : 'info'}>Native fanout returned {fanoutSummary.instances} instance results: {fanoutSummary.errors} instance errors; {fanoutSummary.dryRuns} dry runs. Inspect the native results for warnings and SQL output.</Alert>}
      {receipt.result?.control?.result_json && <Box sx={{my:1}}><StructuredPayloadCard title="Topology execution result" value={receipt.result.control.result_json} rawText={receipt.result.control.result_json} rawAriaLabel="Native topology result JSON" /></Box>}
      {exportRedacted && <Alert severity="warning">Sensitive string values were removed from this guideline export. The downloaded JSON is a redacted copy.</Alert>}
      {typeof exported==='string' && <Button onClick={()=> {
        const url=URL.createObjectURL(new Blob([exported],{type:'application/json;charset=utf-8'}));
        const link=document.createElement('a');link.href=url;link.download='mysql-routing-guideline.json';link.click();URL.revokeObjectURL(url);
      }}>Download native routing guideline JSON</Button>}
      {receipt.result?.native_json_observation?.native_shell_json_signed_limit && <Alert severity="warning">Stored tags contain unsigned64 integers. MySQL Shell 9.7 options decoding can clamp these to its signed integer limit. The separate SQL tag observation preserves the stored values; the original Shell reply above is unchanged.</Alert>}
      {receipt.result?.native_json_observation && <Box sx={{my:1}}><StructuredPayloadCard title="Observed SQL routing tags" value={receipt.result.native_json_observation.tags} rawAriaLabel="Native topology stored tag JSON" /></Box>}
      {receipt.result?.control?.observation_error && <Alert severity="warning">The native operation returned, but its later result observation failed: {receipt.result.control.observation_error.message}</Alert>}
      {receipt.result?.account_observation && <Box sx={{my:1}}><StructuredPayloadCard title="Observed account state" value={{account:receipt.result.account_observation.account,exists:receipt.result.account_observation.exists,native_grants:receipt.result.account_observation.native_grants,available:receipt.result.account_observation.available,scope:receipt.result.account_observation.scope}} rawAriaLabel="Native account state observation" /></Box>}
      {receipt.result?.output_text && <Box component="details"><summary>Native utility messages</summary><Box component="pre" sx={{whiteSpace:'pre-wrap',maxHeight:300,overflow:'auto'}}>{receipt.result.output_text}</Box></Box>}
      <Button disabled={busy} onClick={()=>run('status',{job_id:receipt.job_id},setReceipt)}>Refresh topology receipt</Button>
      <Button disabled={busy || !ACTIVE.has(receipt.state) && receipt.state!=='reviewed' && !(receipt.state==='unknown' && receipt.durable_tool && receipt.native_process_termination_confirmed!==true)} onClick={()=>run('cancel',{job_id:receipt.job_id},setReceipt)}>Cancel native topology operation</Button>
      <Button disabled={busy || ACTIVE.has(receipt.state)} onClick={()=>run('reconcile',{job_id:receipt.job_id},value=>{setReceipt(value);setObservation(value.observation_digest);})}>Observe current topology target</Button>
      {recovery && <>
        <Alert severity={recovery.qualified && recovery.idle ? 'info' : 'warning'}>{recovery.qualified && recovery.idle ? 'Original native utility sessions have ended and observed clone activity is idle. The original operation outcome is unchanged.' : 'Server-side recovery clearance is unconfirmed. The native target remains protected.'}</Alert>
        <UnifiedDataGrid
          gridRole="table"
          ariaLabel="Native recovery member observations"
          rows={Object.entries(recovery.targets || {}).map(([key, value]) => ({
            id: key,
            member: key,
            visibility: value.qualified ? 'Observed' : 'Unconfirmed',
            idle: value.idle===true ? 'Yes' : value.idle===false ? 'No' : 'Unconfirmed',
          }))}
          columns={[
            {key: 'member', name: 'Member'},
            {key: 'visibility', name: 'Visibility'},
            {key: 'idle', name: 'Idle'},
          ]}
          compact
          searchable={false}
          exportable={false}
        />
      </>}
      {receipt.state==='unknown' && receipt.remote_database_mutation && observation && <>
        <TextField fullWidth label="Confirm uncertain topology target UUID" value={confirmation} onChange={event=>setConfirmation(event.target.value)} />
        <Button disabled={busy || confirmation!==receipt.target.server_uuid || receipt.server_recovery_clearance_required && !(recovery?.qualified && recovery?.idle)} onClick={()=>run('acknowledge',{job_id:receipt.job_id,target_confirmation:confirmation,observation_digest:observation},setReceipt)}>Acknowledge observed topology target</Button>
      </>}
      <StructuredPayloadCard
        title="Topology job receipt summary"
        value={{
          job_id:receipt.job_id,
          state:receipt.state,
          native_operation_outcome:receipt.native_operation_outcome,
          operation:receipt.options?.operation,
          target:receipt.target,
        }}
        rawText={JSON.stringify(receipt,null,2)}
        rawDisclosureLabel="Native topology observations"
      />
    </Box>}
  </Box>;
}
MySQLTopologies.propTypes={post:PropTypes.func.isRequired};
