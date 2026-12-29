import {SQLDialect, MySQL, MariaSQL, PostgreSQL, SQLite, StandardSQL} from '@codemirror/lang-sql';
import {useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Banner} from '../feedback/Indicators';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {Checkbox} from '../primitives/Choice';
import {TextField} from '../primitives/Field';
import FormReference from '../navigation/FormReference';
import CodeEditor from './CodeEditor';
import {formatFirebird} from './firebirdFormatting';
import {firebirdSQLConfig} from './firebirdSyntax';
import {duckdbSQLConfig} from './duckdbSyntax';
import {firebirdExecution} from './firebirdExecution';
import {readSourceFile, saveSourceFile} from './scriptFiles';
import {registerPostgresqlCompletion} from './postgresqlCompletion';
import {postgresqlExecution} from './postgresqlExecution';
import {duckdbExecution} from './duckdbExecution';
import {nativeSQLConfig, registerNativeCompletion} from './nativeCompletion';
import {formatNative} from './nativeFormatting';
import {diagnosticRanges} from './nativeDiagnostics';
import SessionCatalog from './SessionCatalog';
import {mysqlQueryAttributes} from './mysqlQueryAttributes';
import {Dialog as ConfirmDialog} from '../overlays/Dialog';

export default function LanguageSourceEditor({language, source, onChange, post, ensureSession, databaseTargetId, disabled=false, onScriptLock, historySensitive=false, clientSqlDialect=3, resources, onExecute, parameterSource='{}', mysqlAttributeSource='{}', selectRequest=null}) {
  const [syntax, setSyntax] = useState(true);
  const [completion, setCompletion] = useState(null);
  const [prepared, setPrepared] = useState(null);
  const plainEditor = useRef(null);
  const loadInput = useRef(null);
  const syntaxEditor = useRef(null);
  const firebird = language?.language_profile === 'firebird-sql';
  const sqlConfig = useMemo(() => firebirdSQLConfig(language?.editor?.keywords || '', clientSqlDialect, completion?.resources || resources, language?.editor?.reserved_words),
    [language?.editor, clientSqlDialect, resources, completion]);
  const nativeProfile = language?.language_profile || '';
  const scriptParameters = useMemo(() => {
    try {const value = JSON.parse(parameterSource || '{}');
      return value && typeof value === 'object' && Object.keys(value).length === 0 ? value : null;
    } catch {return null;}
  }, [parameterSource]);
  const jsonLanguage = /json|keyvalue|query-api|query-search-api|query-dsl|resp3/.test(nativeProfile);
  const nativeDialect = nativeProfile === 'mariadb-sql' ? MariaSQL : /mysql|tidb|vitess|dolt/.test(nativeProfile) ? MySQL :
    /postgres|cockroach|ysql|xtdb/.test(nativeProfile) ? PostgreSQL : /sqlite/.test(nativeProfile) ? SQLite : StandardSQL;
  const nativeConfig = useMemo(() => completion?.context ? nativeSQLConfig(completion) :
    ({dialect: language?.editor?.keywords ? SQLDialect.define({...nativeDialect.spec, keywords: language.editor.keywords.toLowerCase()}) : nativeDialect}),
  [language?.editor, nativeDialect, completion]);
  const duckdbConfig = useMemo(() => duckdbSQLConfig(language?.editor, resources), [language?.editor, resources]);
  const [validation, setValidation] = useState(null);
  const [automaticChecking, setAutomaticChecking] = useState(false);
  const [probing, setProbing] = useState(false);
  const lastAutomaticCheck = useRef(null);
  const [plan, setPlan] = useState(null);
  const [preparedSource, setPreparedSource] = useState(null);
  const [preparedAttributeSource, setPreparedAttributeSource] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const [checking, setChecking] = useState(false);
  const generation = useRef(0);
  const mounted = useRef(true);
  const inFlight = useRef(false);
  const nativeCompletionState = useRef(null);
  const completionEpoch = useRef({values: [], revision: 0});
  const completionValues = [nativeProfile, databaseTargetId, clientSqlDialect, post, ensureSession,
    disabled, running, plan?.occurrence_id, plan?.unresolved];
  if (completionValues.some((value, index) => value !== completionEpoch.current.values[index])) {
    completionEpoch.current = {values: completionValues, revision: completionEpoch.current.revision + 1};
  }
  nativeCompletionState.current = {active: mounted.current,
    blocked: disabled || running || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved),
    scope: nativeProfile + ':' + databaseTargetId + ':' + clientSqlDialect + ':' + completionEpoch.current.revision,
    nativeProfile, clientSqlDialect, databaseTargetId, post, ensureSession, onError: setError, onMetadata: setCompletion};
  useEffect(() => {
    const editor = syntaxEditor.current;
    editor?.removeErrorMark?.();
    if (!editor || validation?.checked_source !== source) return;
    for (const range of diagnosticRanges(source, validation.diagnostics || [])) {
      const first = editor.state.doc.lineAt(range.from), last = editor.state.doc.lineAt(range.to);
      editor.setErrorMark?.({line: first.number, pos: range.from - first.from},
        {line: last.number, pos: range.to - last.from});
    }
  }, [validation, source, syntax]);
  useEffect(() => {
    const state = nativeCompletionState.current;
    if (!automaticChecking || probing || state.blocked || !source.trim() ||
      !['mysql-sql', 'mariadb-sql', 'postgresql-sql', 'duckdb-sql', 'sqlite-sql', 'firebird-sql'].includes(nativeProfile)) return undefined;
    const identity = [source, state.scope, post, completion?.context?.context_revision];
    if (lastAutomaticCheck.current?.every((value, index) => value === identity[index])) return undefined;
    const timer = setTimeout(async () => {
      const token = generation.current;
      lastAutomaticCheck.current = identity;
      setProbing(true);
      try {
        const result = await post({action: 'source_validate', session_id: await ensureSession(), source,
          database_target_id: databaseTargetId, ...(firebird ? {client_sql_dialect: clientSqlDialect} : {})});
        if (mounted.current && token === generation.current && !nativeCompletionState.current.blocked)
          setValidation({...result, checked_source: source});
      } catch (failure) {
        if (mounted.current && token === generation.current) setError('Automatic native checking is unavailable: ' + failure.message);
      } finally {if (mounted.current) setProbing(false);}
    }, 1200);
    return () => clearTimeout(timer);
  }, [source, nativeProfile, databaseTargetId, clientSqlDialect, post, disabled, running, plan, automaticChecking, probing, completion?.context?.context_revision]);
  const bindEditor = editor => {
    syntaxEditor.current = editor;
    if (nativeProfile === 'postgresql-sql') registerPostgresqlCompletion(editor,
      () => ({...nativeCompletionState.current, active: mounted.current}));
    else if (['mysql-sql', 'mariadb-sql', 'sqlite-sql', 'duckdb-sql', 'firebird-sql'].includes(nativeProfile))
      registerNativeCompletion(editor, () => ({...nativeCompletionState.current, active: mounted.current}));
  };
  const completionGeneration = useRef(0);
  const fileGeneration = useRef(0);
  useEffect(() => {fileGeneration.current++;}, [source, nativeProfile, databaseTargetId, disabled, running, plan]);
  const loadFile = async event => {
    const file = event.target.files?.[0]; event.target.value = '';
    if (!file || disabled || running || plan?.occurrence_id || plan?.unresolved) return;
    const token = ++fileGeneration.current;
    try {
      const text = await readSourceFile(file);
      if (mounted.current && token === fileGeneration.current) {onChange(text); setError('');}
    } catch (failure) {if (mounted.current && token === fileGeneration.current) setError(failure.message);}
  };
  useEffect(() => {
    completionGeneration.current++; setCompletion(null);
    return () => {completionGeneration.current++;};
  }, [post, databaseTargetId, nativeProfile, clientSqlDialect]);
  const fetchCompletion = async () => firebird ?
    await post({action: 'firebird_editor_metadata', database_target_id: databaseTargetId}) :
    (await post({action: 'source_complete', session_id: await ensureSession(), source,
      source_before_cursor: source, database_target_id: databaseTargetId})).editor_context;
  const loadCompletion = async () => {
    const current = ++completionGeneration.current;
    setChecking(true); setError('');
    try {
      const value = await fetchCompletion();
      if(current === completionGeneration.current) setCompletion(value);
    } catch(failure) {if(current === completionGeneration.current) setError(failure.message);}
    finally {if(current === completionGeneration.current) setChecking(false);}
  };
  // Browse data (owner direction 2026-11-05, 2026-11-06): the connector's
  // provider builds the text that reads every record of the chosen object,
  // in its own language; the workspace passes it here. Text already in the
  // editor is replaced only when the user agrees. The statement is never run
  // automatically.
  const [pendingSource, setPendingSource] = useState(null);
  const sourceRef = useRef(source);
  // The last statement Browse data or the SQL builder put in the editor;
  // replacing it unchanged loses nothing the user wrote, so it needs no
  // question.
  const browseSource = useRef(null);
  // Never replace the text under a statement that is running or awaiting
  // its outcome.
  const editorBusy = useRef(false);
  editorBusy.current = disabled || running || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved);
  sourceRef.current = source;
  useEffect(() => {
    const built = selectRequest?.source;
    if(typeof built !== 'string' || !built) return;
    setError('');
    // Browse data and the SQL builder both put text here; ``what`` and
    // ``retry`` name the one that did.
    const what = selectRequest.what || 'Browse data';
    const retry = selectRequest.retry || 'use Browse data again';
    if(selectRequest.languageProfile && selectRequest.languageProfile !== nativeProfile) {
      setError(`${what.charAt(0).toUpperCase()}${what.slice(1)} is written in ` +
        `${selectRequest.languageTitle || selectRequest.languageProfile}. Choose that dialect, then ${retry}.`);
      return;
    }
    if(editorBusy.current) {
      setError(`Finish or cancel the current statement before ${what} replaces the editor text.`);
      return;
    }
    const existing = sourceRef.current.trim();
    const replaceable = [built, browseSource.current,
      typeof language?.starter_source === 'string' ? language.starter_source : null]
      .filter((text) => typeof text === 'string').map((text) => text.trim());
    if(!existing || replaceable.includes(existing)) {browseSource.current = built; onChange(built);}
    else setPendingSource(built);
  }, [selectRequest?.nonce]);
  const format = async () => {
    if(disabled || running || plan?.occurrence_id) return;
    const token = ++generation.current; setChecking(true);
    try {
      if (firebird) {onChange(formatFirebird(source)); setError(''); return;}
      const session = await ensureSession();
      let context = {engine: nativeProfile.replace(/-sql$/, '')};
      if (nativeProfile !== 'firebird-sql') {
        const result = await post({action: 'source_complete', session_id: session, source,
          source_before_cursor: source, database_target_id: databaseTargetId});
        context = result.editor_context?.context;
      }
      const formatted = formatNative(source, context);
      const checked = await post({action: 'source_validate', session_id: session,
        source: formatted, database_target_id: databaseTargetId});
      if (checked.grammar_valid === false) throw new Error('Native grammar checking rejected the formatted source; the original was preserved');
      if (mounted.current && token === generation.current) {onChange(formatted); setError('');}
    } catch(failure) {if (mounted.current && token === generation.current) setError(failure.message);}
    finally {if (mounted.current && token === generation.current) setChecking(false);}
  };
  const prepareExecution = async (mode) => {
    const current = ++generation.current;
    setChecking(true);
    try {
      const selection = syntax ? syntaxEditor.current?.state.selection.main : null;
      const cursor = selection?.head ?? (plainEditor.current?.selectionDirection === 'backward' ?
        plainEditor.current.selectionStart : (plainEditor.current?.selectionEnd ?? 0));
      const from = mode === 'selection' ? (selection?.from ?? plainEditor.current?.selectionStart ?? 0) : cursor;
      const to = mode === 'selection' ? (selection?.to ?? plainEditor.current?.selectionEnd ?? from) : cursor;
      const nativeValidate = async input => post({
        action: 'source_validate', session_id: await ensureSession(), source: input,
        database_target_id: databaseTargetId,
      });
      const value = firebird ? firebirdExecution(source, mode, from, to) :
        nativeProfile === 'duckdb-sql' ?
          await duckdbExecution(source, mode, from, to, nativeValidate) :
          await postgresqlExecution(source, mode, from, to, nativeValidate);
      if (!mounted.current || current !== generation.current) return;
      setPrepared({...value, original: source});
      setError('');
    } catch(failure) {
      if (mounted.current && current === generation.current) {setPrepared(null); setError(failure.message);}
    } finally {if (mounted.current) setChecking(false);}
  };
  useEffect(() => {generation.current++;setValidation(null);setPrepared(null);setChecking(false);},
    [source, language?.language_profile, databaseTargetId, post, clientSqlDialect, ensureSession]);
  useEffect(() => {mounted.current=true;return () => {mounted.current=false;generation.current++;};}, []);
  const send = (payload) => post({...payload, database_target_id: databaseTargetId});
  const inspect = async (script, executionSource=source, validateScript=false) => {
    const current=++generation.current;setChecking(true);setError('');
    try {
      if (script && !scriptParameters) throw new Error('Retained scripts require an empty parameter object or array. Clear the query bindings first.');
      const attributes=script && nativeProfile==='mysql-sql' ? mysqlQueryAttributes(mysqlAttributeSource) : undefined;
      if (script && plan?.plan_id) {
        await send({action:'native_script_discard',plan_id:plan.plan_id});
      }
      const result=await send({action:script ? 'native_script_prepare' : 'source_validate',
        session_id:await ensureSession(), source:executionSource,
        ...(validateScript ? {script: true} : {}),
        ...(script ? {parameters: scriptParameters} : {}),
        ...(attributes && Object.keys(attributes).length ? {mysql_query_attributes:attributes} : {}),
        ...(script && ['firebird-sql', 'postgresql-sql', 'mysql-sql', 'mariadb-sql', 'duckdb-sql'].includes(nativeProfile) ? {history_sensitive: historySensitive} : {}),
        ...(nativeProfile === 'firebird-sql' ? {client_sql_dialect: clientSqlDialect} : {})});
      if (!mounted.current || current!==generation.current) return;
      if(result.sql_history?.warning) setError(result.sql_history.warning);
      if(script){setPlan(result);setPreparedSource(source);setPreparedAttributeSource(mysqlAttributeSource);setValidation(result.validation ? {...result.validation, checked_source: executionSource} : null);}
      else setValidation({...result, checked_source: executionSource});
    } catch(e){if(mounted.current && current===generation.current)setError(e.message);}
    finally {if(mounted.current)setChecking(false);}
  };
  useEffect(() => {
    if(!running || !plan || inFlight.current) return undefined;
    if(['complete','stopped','invalid'].includes(plan.state)) {
      setRunning(false);onScriptLock(Boolean(plan.unresolved));return undefined;
    }
    const timer=setTimeout(async () => {
      inFlight.current=true;
      try {
        const result=await send({action:'native_script_advance',plan_id:plan.plan_id,revision:plan.revision});
        if(mounted.current) {
          setPlan(result);
          if(result.observation_unavailable){setRunning(false);setError('Observation unavailable. Resume checks this execution; it does not replay it.');}
        }
      } catch(e){if(mounted.current){setRunning(false);setError(e.message+' — do not rerun; resume the retained plan.');}}
      finally{inFlight.current=false;}
    }, plan.state==='waiting' ? 400 : 0);
    return () => clearTimeout(timer);
  }, [running, plan]);
  const stop = async () => {
    try {
      const result=await send({action:'native_script_stop',plan_id:plan.plan_id});
      if(mounted.current){setPlan(result);setRunning(result.state==='waiting');onScriptLock(result.state==='waiting' || Boolean(result.unresolved));}
    } catch(e){if(mounted.current)setError(e.message);}
  };
  return <FormReference formKey="query-editor" sx={{display: 'flex', flexDirection: 'column', height: '50%',
    flex: '0 0 auto', minHeight: 160, maxHeight: '60%', resize: 'vertical', overflow: 'auto'}}>
    <ConfirmDialog open={pendingSource !== null} title="Replace the editor text?"
      onClose={() => setPendingSource(null)}
      actions={<>
        <Button onClick={() => setPendingSource(null)}>Keep current text</Button>
        <Button intent="primary" disabled={disabled || running || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved)}
          onClick={() => {browseSource.current = pendingSource; onChange(pendingSource); setPendingSource(null);}}>Replace</Button>
      </>}>
      <Box component="p" sx={{mt: 0}}>The editor already holds text. Replace it with this statement?</Box>
      <Box component="pre" sx={{m: 0, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere'}}>{pendingSource}</Box>
    </ConfirmDialog>
    <Box component="details" sx={{flexShrink: 0, maxHeight: '45%', overflow: 'auto'}}><summary>Source tools</summary>
      {!firebird && ['mysql-sql', 'mariadb-sql', 'postgresql-sql', 'duckdb-sql', 'sqlite-sql'].includes(nativeProfile) &&
        <Button disabled={disabled || checking || running || Boolean(plan?.occurrence_id)} onClick={format}>Format native source</Button>}
      <Button onClick={() => loadInput.current?.click()} disabled={disabled || running || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved)}>
        Load source file<input ref={loadInput} hidden type="file" accept={jsonLanguage ? '.json,.txt,application/json,text/plain' : '.sql,.txt,text/plain,application/sql'}
          aria-label="Load source file" disabled={disabled || running || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved)} onChange={loadFile} onClick={event => event.stopPropagation()} />
      </Button>
      <Button disabled={!source} onClick={() => {
        try {saveSourceFile(source, (nativeProfile.replace(/[^a-z0-9_-]/gi, '_') || 'query') + (jsonLanguage ? '.json' : '.sql')); setError('');}
        catch (failure) {setError(failure.message);}
      }}>Save source file</Button>
      {(firebird || ['postgresql-sql', 'duckdb-sql'].includes(nativeProfile)) && <Box>
        {firebird && <><Button disabled={disabled || running} onClick={() => setSyntax(!syntax)}>{syntax ? 'Plain text editor' : 'Syntax editor'}</Button>
          <Button disabled={disabled || running || Boolean(plan?.occurrence_id)} onClick={format}>Format Firebird source</Button></>}
        {['selection', 'current', 'from-cursor'].map(mode => <Button key={mode}
          disabled={disabled || checking || running || !onExecute || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved)}
          onClick={() => prepareExecution(mode)}>{({'selection': 'Prepare selection', 'current': 'Prepare current statement', 'from-cursor': 'Prepare from cursor'})[mode]}</Button>)}
      </Box>}
      {(firebird || ['postgresql-sql', 'duckdb-sql'].includes(nativeProfile)) && prepared?.original === source && <Box sx={{my: 1}}>
        <Banner status="info">Review the prepared {prepared.scriptMode ? 'script, including inherited client settings and any transaction commands' : 'native statement'}.
          {prepared.scriptMode ? ' Scripts require empty parameter bindings.' : ' Existing ordered parameters apply.'}
        No SQL has been executed by preparing this source.</Banner>
        <TextField multiline fullWidth minRows={3} label="Prepared execution source"
          value={prepared.source} InputProps={{readOnly: true}} />
        <Button disabled={disabled || checking || running || !onExecute} onClick={() => {
          const value = prepared; setPrepared(null);
          if (!firebird && value.scriptMode) inspect(true, value.source);
          else onExecute(value.source, value.scriptMode);
        }}>{!firebird && prepared.scriptMode ? 'Preview prepared script' : 'Run prepared source'}</Button>
      </Box>}
      <Button disabled={disabled || checking || running || Boolean(plan?.occurrence_id)} onClick={() => inspect(false)}>Check source</Button>
      {firebird && <Button disabled={disabled || checking || running} onClick={() => inspect(false, source, true)}>Check Firebird script</Button>}
      {['mysql-sql', 'mariadb-sql', 'postgresql-sql', 'duckdb-sql', 'sqlite-sql', 'firebird-sql'].includes(nativeProfile) &&
        <Checkbox checked={automaticChecking} onChange={checked => setAutomaticChecking(checked)}
          label={probing ? 'Checking native grammar…' : 'Check while typing'} />}
      {language?.tooling?.script_framing && <FormReference formKey="script">
        {!scriptParameters && <Banner status="info">Clear query bindings to prepare or run a retained script.</Banner>}
        {plan?.plan_id && nativeProfile==='mysql-sql' && preparedAttributeSource!==mysqlAttributeSource &&
          <Banner status="info">Query attributes changed. Preview the script again before running it.</Banner>}
        <Button disabled={disabled || checking || running || Boolean(plan?.occurrence_id)} onClick={() => inspect(true)}>Preview script</Button>
        <Button disabled={!plan?.plan_id || !['ready','waiting'].includes(plan.state) || preparedSource!==source || running || disabled || !scriptParameters ||
        nativeProfile==='mysql-sql' && preparedAttributeSource!==mysqlAttributeSource}
        onClick={() => {setRunning(true);onScriptLock(true);}}>Run / resume retained script</Button>
        <Button disabled={!plan?.plan_id || ['stopped','complete'].includes(plan.state)} onClick={stop}>Stop after current statement</Button>
        {plan && <Box component="pre" aria-label="Script progress" sx={{whiteSpace:'pre-wrap'}}>{JSON.stringify({plan_id:plan.plan_id,state:plan.state,next_statement:plan.next_statement,statements:plan.statements?.map(s=>({ordinal:s.ordinal,source:s.source})),history:plan.history,stop_reason:plan.stop_reason},null,2)}</Box>}
      </FormReference>}
      {error && <Banner status="error">{error}</Banner>}
      {['postgresql-sql','duckdb-sql','sqlite-sql'].includes(nativeProfile) && <SessionCatalog post={post} ensureSession={ensureSession} databaseTargetId={databaseTargetId}
        engine={nativeProfile.split('-')[0]}
        disabled={disabled || checking || running || Boolean(plan?.occurrence_id) || Boolean(plan?.unresolved)} />}
      {validation && <Box role="status">
        <Banner status={validation.diagnostics?.length ? 'warning' : 'info'}>{validation.scope || validation.authority} SQL grammar: {validation.grammar_valid===true ? 'accepted by the reported parser' : validation.grammar_valid===false ? 'rejected' : 'not checked'}.</Banner>
        {(validation.diagnostics || []).map((d,i)=><Banner key={i} status={d.severity === 'warning' ? 'warning' : 'error'}>{d.line}:{d.column} — {d.message}</Banner>)}
      </Box>}
    </Box>
    {syntax ? <>
      <Box sx={{flex: '1 1 auto', minHeight: 100, overflow: 'auto'}}><CodeEditor label="Query source" value={source} onChange={onChange}
        language={jsonLanguage ? 'json' : firebird ? 'firebird' : 'sql'} sqlConfig={completion?.context ? nativeConfig : firebird ? sqlConfig : nativeProfile === 'duckdb-sql' ? duckdbConfig : nativeConfig} autocomplete autocompleteOnKeyPress
        currEditor={bindEditor}
        formatOverride={['firebird-sql', 'mysql-sql', 'mariadb-sql', 'postgresql-sql', 'duckdb-sql', 'sqlite-sql'].includes(nativeProfile) ? format : undefined}
        disabled={disabled || running || Boolean(plan?.occurrence_id)} /></Box>
      {['firebird-sql', 'mysql-sql', 'mariadb-sql', 'duckdb-sql', 'sqlite-sql'].includes(nativeProfile) &&
        <Button disabled={disabled || checking || running} onClick={loadCompletion}>Refresh metadata completion</Button>}

      {completion?.resources && <Banner status={completion.truncated ? 'warning' : 'info'}>{completion.coverage}.
        {completion.resources.length} of {completion.visible_resource_count} visible resources loaded.
        {completion.truncated ? ' Completion is truncated.' : ''}</Banner>}
      {completion && !completion.resources && completion.truncated && <Banner status="warning">Native completion is truncated; narrow the source prefix.</Banner>}
    </> : <TextField multiline minRows={7} value={source} ref={plainEditor}
      disabled={disabled || running || Boolean(plan?.occurrence_id)}
      onChange={event => onChange(event.target.value)} inputProps={{'aria-label':'Query source'}}
      label="Query source"
      helperText={'Validation: '+(language?.tooling?.validation_authority || 'unavailable')+'. Native execution remains the grammar/semantic authority.'} />}
  </FormReference>;
}
LanguageSourceEditor.propTypes={parameterSource:PropTypes.string,mysqlAttributeSource:PropTypes.string,onExecute:PropTypes.func,resources:PropTypes.array,historySensitive:PropTypes.bool,clientSqlDialect:PropTypes.number,language:PropTypes.object,source:PropTypes.string.isRequired,onChange:PropTypes.func.isRequired,post:PropTypes.func.isRequired,ensureSession:PropTypes.func.isRequired,databaseTargetId:PropTypes.string,disabled:PropTypes.bool,onScriptLock:PropTypes.func.isRequired,selectRequest:PropTypes.shape({source:PropTypes.string,languageProfile:PropTypes.string,languageTitle:PropTypes.string,nonce:PropTypes.oneOfType([PropTypes.number,PropTypes.string]),what:PropTypes.string,retry:PropTypes.string})};
