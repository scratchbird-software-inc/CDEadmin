import {useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import {Alert, Box, Button} from '@mui/material';
import {DDNDesignerSurface, DDNViewerSurface} from '../cdeadmin_ui/integrations/ddn';
import {validateDDNSnapshot} from '../cdeadmin_ui/integrations/ddn/contracts';
import {Dialog} from '../cdeadmin_ui/overlays/Dialog';
import FirebirdDesignStorage from './FirebirdDesignStorage';
import {refreshDesign} from '../cdeadmin_ui/integrations/ddn/designMerge';

export function nativeCatalogSnapshot(value) {
  const {format, entry, view, files} = validateDDNSnapshot(value);
  return {format, entry, view, files: {...files}};
}

export default function FirebirdCatalogDesigner({baseline, disabled, onReview, post, databaseTargetId, engine='firebird',storage=true}) {
  const [open, setOpen] = useState(false), [error, setError] = useState('');
  const [draft, setDraft] = useState(null), [ready, setReady] = useState(false);
  const editor = useRef(null), seed = useRef(null);
  const original = useRef(null);
  const [merging, setMerging] = useState(false), [changed, setChanged] = useState(false);
  const epoch = useRef(0);
  const initial = useMemo(() => {
    if (!baseline) return null;
    try {
      return nativeCatalogSnapshot(baseline.trimStart().startsWith('{') ? JSON.parse(baseline) : {
        format: 'ddn-source-workspace@1', entry: 'catalog.sbnd', view: 'inventory_1', files: {'catalog.sbnd': baseline},
      });
    } catch {return null;}
  }, [baseline]);
  useEffect(() => {
    epoch.current++; setMerging(false);
    if (original.current && (draft || open)) {setChanged(JSON.stringify(original.current) !== JSON.stringify(initial)); return;}
    setOpen(false); setReady(false); setError(''); editor.current = null; original.current = initial;
  }, [initial]);
  useEffect(() => () => {epoch.current++;}, []);
  const capture = async (review) => {
    try {
      if (!editor.current) throw new Error('The SBN editor is not ready.');
      const value = await editor.current.snapshot();
      const metadata = nativeCatalogSnapshot(value);
      if (review) onReview(JSON.stringify(metadata), JSON.stringify(original.current));
      setDraft(value); setOpen(false); editor.current = null; setReady(false); setError('');
    } catch (failure) {setError(failure.message || 'Unable to capture the current catalog design.');}
  };
  return <Box>
    <Button variant="outlined" disabled={disabled || merging || !initial} onClick={() => {
      window.dispatchEvent(new CustomEvent('scratchrobin:open-app-surface', {
        detail: {appId: 'erd-designer', engine, databaseTargetId, snapshot: draft || initial},
      }));
    }}>Open in ERD Designer</Button>
    <Button disabled={disabled || merging || !initial} onClick={() => {
      seed.current = draft || initial; editor.current = null; setReady(false); setError(''); setOpen(true);
    }}>Edit catalog design in SBN</Button>
    {changed && <Alert severity="warning">A newer native capture is available. The authored design and original baseline are retained.</Alert>}
    <Button disabled={disabled || open || merging || !post || !draft || !initial} onClick={async () => {
      const serial = ++epoch.current; setMerging(true); setError('');
      try {
        const value = await refreshDesign(post, original.current, draft, initial);
        if (serial !== epoch.current) return;
        setDraft(value); original.current = initial; setChanged(false);
      } catch (failure) {if (serial === epoch.current) setError(failure.message);}
      finally {if (serial === epoch.current) setMerging(false);}
    }}>Merge latest native catalog into design</Button>
    {!open && error && <Alert severity="error">{error}</Alert>}
    {!open && draft && typeof DDNViewerSurface === 'function' && (
      <Box sx={{maxHeight: 280, overflow: 'auto', my: 1}}>
        <DDNViewerSurface presentation snapshot={draft} />
      </Box>
    )}
    {storage && <FirebirdDesignStorage post={post} databaseTargetId={databaseTargetId} kind="catalog" engine={engine} disabled={disabled || merging || open || !initial}
      capture={() => ({snapshot: draft || initial, baseline: original.current})}
      onLoad={value => {setDraft(value.snapshot); original.current = value.baseline; setError('');
        setChanged(JSON.stringify(value.baseline) !== JSON.stringify(initial));}} />}
    <Dialog
      open={open}
      size="fullscreen"
      formKey={`${engine}-catalog-designer`}
      title="Catalog design — native changes require separate review and confirmation."
      onClose={() => {if (ready && !disabled) capture(false); else {setOpen(false); editor.current = null; setReady(false); setError('');}}}
      actions={
        <>
          <Button disabled={!ready || disabled} onClick={() => capture(true)}>Use design for native review</Button>
          <Button disabled={!ready || disabled} onClick={() => capture(false)}>Keep draft and return</Button>
          <Button disabled={disabled} onClick={() => {setOpen(false); editor.current = null; setReady(false); setError('');}}>Discard editor changes</Button>
        </>
      }
    >
      <Alert severity="info">Edit native_json for database definitions. Diagram labels and layout do not rename database objects. The complete catalog is retained across inventory views.</Alert>
      {error && <Alert severity="error">{error}</Alert>}
      <Box sx={{height: '72vh', minHeight: 360}}>
        {open && <DDNDesignerSurface snapshot={seed.current}
          onReady={value => {editor.current = value; setReady(true);}}
          onError={failure => {setReady(false); setError(failure.message || 'SBN editor unavailable.');}} />}
      </Box>
    </Dialog>
  </Box>;
}
FirebirdCatalogDesigner.propTypes = {baseline: PropTypes.string, disabled: PropTypes.bool, onReview: PropTypes.func.isRequired,
  post: PropTypes.func, databaseTargetId: PropTypes.string,
  engine: PropTypes.oneOf(['firebird', 'duckdb', 'sqlite']),storage:PropTypes.bool};
