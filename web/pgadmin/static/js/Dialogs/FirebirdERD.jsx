import {useEffect, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Alert, Box, Button, Checkbox, FormControlLabel} from '@mui/material';
import {DDNDesignerSurface, DDNViewerSurface} from '../cdeadmin_ui/integrations/ddn';
import {validateDDNSnapshot} from '../cdeadmin_ui/integrations/ddn/contracts';
import FormReference from '../cdeadmin_ui/navigation/FormReference';
import {Dialog} from '../cdeadmin_ui/overlays/Dialog';
import FirebirdDesignStorage from './FirebirdDesignStorage';
import {refreshDesign} from '../cdeadmin_ui/integrations/ddn/designMerge';

export default function FirebirdERD({diagram, post, databaseTargetId, generation, onReview, onReviewBusyChange, engine='firebird'}) {
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState(null);
  const [draft, setDraft] = useState(diagram.snapshot);
  const selected = useRef({entry: diagram.snapshot?.entry, view: diagram.snapshot?.view});
  const seed = useRef(diagram.snapshot);
  const baseline = useRef(diagram.snapshot);
  const [merging, setMerging] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [allowNewColumns, setAllowNewColumns] = useState(false);
  const [allowColumnRenames, setAllowColumnRenames] = useState(false);
  const [allowForeignKeys, setAllowForeignKeys] = useState(false);
  const [allowTemporalHistory, setAllowTemporalHistory] = useState(false);
  const [allowRebuilds, setAllowRebuilds] = useState(false);
  const editor = useRef(null);
  const fileToken = useRef(0);
  useEffect(() => {fileToken.current++; setMerging(false); setReviewing(false);}, [diagram.snapshot]);
  useEffect(() => {
    fileToken.current++; setAllowTemporalHistory(false); setAllowRebuilds(false); setAllowForeignKeys(false); setAllowColumnRenames(false); setAllowNewColumns(false); setEditing(false); setError(null); setDraft(diagram.snapshot);
    selected.current = {entry: diagram.snapshot?.entry, view: diagram.snapshot?.view};
    seed.current = baseline.current = diagram.snapshot; editor.current = null;
  }, [engine, databaseTargetId]);
  useEffect(() => () => {fileToken.current++;}, []);
  useEffect(() => () => onReviewBusyChange?.(false), [onReviewBusyChange]);
  const snapshot = () => ({...draft, ...selected.current});
  const download = (content, name, type) => {
    const url = URL.createObjectURL(new Blob([content], {type}));
    const link = document.createElement('a'); link.href = url; link.download = name; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const captureEditor = async () => {
    const value = editor.current ? await editor.current.snapshot() : draft;
    setDraft(value); selected.current = {entry: value.entry, view: value.view};
    return value;
  };
  const closeEditor = async () => {
    try {await captureEditor(); editor.current = null; setEditing(false);}
    catch {setError('Unable to capture the current design. Keep the editor open and download it from SBN.');}
  };
  if (diagram.unavailable) return <Alert severity="warning">Relational diagram unavailable: {diagram.unavailable}</Alert>;
  return <Box sx={{display: 'flex', flexDirection: 'column', minHeight: 600, gap: 1}}>
    <FormReference formKey={`${engine}-relational-diagram`} />
    <Alert severity="info">Native tables, views, columns and foreign keys. Diagram edits do not alter the database. Save a design revision or download it to retain changes. Native application requires schema reconciliation and explicit review.</Alert>
    {(diagram.warnings || []).map((warning, index) => <Alert severity="warning" key={index}>{warning}</Alert>)}
    <Box sx={{display: 'flex', flexWrap: 'wrap', gap: 1}}>
      <Button variant="outlined" disabled={editing || merging || reviewing} onClick={() => {
        window.dispatchEvent(new CustomEvent('scratchrobin:open-app-surface', {
          detail: {appId: 'erd-designer', engine, databaseTargetId, snapshot: snapshot()},
        }));
      }}>Open in ERD Designer</Button>
      <Button disabled={editing || merging || reviewing} onClick={() => {
        seed.current = snapshot(); editor.current = null; setEditing(true);
      }}>Edit relational diagram in SBN</Button>
      <Button component="label" disabled={merging || reviewing}>Load relational design
        <input hidden type="file" disabled={merging || reviewing} aria-label="Relational design file" onChange={async event => {
          const file = event.target.files?.[0]; event.target.value = ''; if (!file) return;
          const serial = ++fileToken.current;
          try {
            if (file.size > 8 * 1024 * 1024) throw new Error();
            const loaded = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer()));
            const value = {...loaded, ...validateDDNSnapshot(loaded)};
            if (serial !== fileToken.current) return;
            setEditing(false); setDraft(value); selected.current = {entry: value.entry, view: value.view}; setError(null);
          } catch {if (serial === fileToken.current) setError('Load a valid UTF-8 SBN workspace JSON file, maximum 8 MiB.');}
        }} />
      </Button>
      <Button onClick={async () => download(JSON.stringify(editing ? await captureEditor() : snapshot()), `${engine}-relations.sbnd-workspace.json`, 'application/json')}>Download relational design</Button>
    </Box>
    <FirebirdDesignStorage post={post} databaseTargetId={databaseTargetId} kind="relations" engine={engine} disabled={editing || merging || reviewing}
      capture={() => ({snapshot: snapshot(), baseline: baseline.current})}
      onLoad={value => {setDraft(value.snapshot); baseline.current = value.baseline;
        selected.current = {entry: value.snapshot.entry, view: value.snapshot.view}; setError(null);}} />
    {['mysql', 'mariadb'].includes(engine) && post && onReview && <FormControlLabel label="Include new graphical columns"
      control={<Checkbox checked={allowNewColumns} disabled={editing || merging || reviewing}
        onChange={event => setAllowNewColumns(event.target.checked)} />} />}
    {['mysql', 'mariadb'].includes(engine) && post && onReview && <FormControlLabel label="Include graphical column renames"
      control={<Checkbox checked={allowColumnRenames} disabled={editing || merging || reviewing}
        onChange={event => setAllowColumnRenames(event.target.checked)} />} />}
    {['mysql', 'mariadb'].includes(engine) && post && onReview && <FormControlLabel label="Include foreign key design changes"
      control={<Checkbox checked={allowForeignKeys} disabled={editing || merging || reviewing}
        onChange={event => setAllowForeignKeys(event.target.checked)} />} />}
    {['sqlite', 'duckdb'].includes(engine) && post && onReview && <FormControlLabel label="Include constraint additions and drops that rebuild the table (copies every row)"
      control={<Checkbox checked={allowRebuilds} disabled={editing || merging || reviewing}
        onChange={event => setAllowRebuilds(event.target.checked)} />} />}
    {engine === 'mariadb' && post && onReview && <FormControlLabel label="Accept native KEEP-history semantics for temporal schema changes"
      control={<Checkbox checked={allowTemporalHistory} disabled={editing || merging || reviewing}
        onChange={event => setAllowTemporalHistory(event.target.checked)} />} />}
    {post && onReview && <Button disabled={editing || merging || reviewing || (!generation && !['mysql', 'mariadb', 'sqlite', 'duckdb'].includes(engine))} onClick={async () => {
      const serial = ++fileToken.current; setReviewing(true); onReviewBusyChange?.(true); setError(null);
      const document = value => ({format: value.format, entry: value.entry, view: value.view, files: value.files});
      try {
        const result = await post({action: `${engine}_relational_review`, request: {...(['sqlite', 'duckdb'].includes(engine) ? {database_target_id: databaseTargetId, ...(allowRebuilds ? {allow_rebuilds: true} : {})} : ['mysql', 'mariadb'].includes(engine) ? {database_target_id: databaseTargetId, ...(allowNewColumns ? {allow_new_columns: true} : {}), ...(allowColumnRenames ? {allow_column_renames: true} : {}), ...(allowForeignKeys ? {allow_foreign_keys: true} : {}), ...(engine === 'mariadb' && allowTemporalHistory ? {allow_temporal_history: true} : {})} : {generation}),
          original: document(baseline.current), snapshot: document(snapshot())}});
        if (serial !== fileToken.current) return;
        await onReview(result);
      } catch (failure) {if (serial === fileToken.current) setError(failure.response?.data?.errormsg || failure.message || 'Unable to prepare relational review.');}
      finally {if (serial === fileToken.current) {setReviewing(false); onReviewBusyChange?.(false);}}
    }}>Review relational metadata changes</Button>}
    {JSON.stringify(baseline.current) !== JSON.stringify(diagram.snapshot) &&
      <Alert severity="warning">The native relational capture has changed. Your design and its original baseline are retained.</Alert>}
    <Button disabled={editing || merging || reviewing || !post || !diagram.snapshot} onClick={async () => {
      const serial = ++fileToken.current; setMerging(true); setError(null);
      try {
        const value = await refreshDesign(post, baseline.current, snapshot(), diagram.snapshot);
        if (serial !== fileToken.current) return;
        setDraft(value); baseline.current = diagram.snapshot;
      } catch (failure) {if (serial === fileToken.current) setError(failure.message);}
      finally {if (serial === fileToken.current) setMerging(false);}
    }}>Merge latest native relations into design</Button>
    {engine === 'firebird' && <Alert severity="info">Field datatype, nullable and description edits can prepare native review for existing columns. Domains, arrays, computed values, identities and explicit lifecycle changes retain their native definitions. Labels, layout and hidden fields never imply rename or deletion.</Alert>}
    {error && <Alert severity="error">{error}</Alert>}
    {!editing && <DDNViewerSurface snapshot={draft} onSelectionChange={value => {selected.current = value;}} />}
    <Dialog
      open={editing}
      size="fullscreen"
      formKey={`${engine}-relational-diagram`}
      title="Relational design — database changes require separate native review and explicit application."
      onClose={closeEditor}
      actions={
        <>
          <Button onClick={async () => {
            try {download(JSON.stringify(await captureEditor()), `${engine}-relations.sbnd-workspace.json`, 'application/json');}
            catch {setError('Unable to capture the current design. Keep the editor open and retry.');}
          }}>Download edited design</Button>
          <Button onClick={closeEditor}>Return to diagram viewer</Button>
        </>
      }
    >
      {error && <Alert severity="error">{error}</Alert>}
      <Box sx={{height: '74vh', minHeight: 380}}>
        {editing && <DDNDesignerSurface snapshot={seed.current} onReady={value => {editor.current = value;}}
          onChange={value => {setDraft(value); selected.current = {entry: value.entry, view: value.view};}}
          onExport={svg => download(svg, `${engine}-relations.svg`, 'image/svg+xml')} />}
      </Box>
    </Dialog>
  </Box>;
}
FirebirdERD.propTypes = {engine: PropTypes.oneOf(['firebird', 'mysql', 'mariadb', 'sqlite', 'duckdb']), diagram: PropTypes.object.isRequired, post: PropTypes.func, databaseTargetId: PropTypes.string,
  generation: PropTypes.string, onReview: PropTypes.func, onReviewBusyChange: PropTypes.func};
