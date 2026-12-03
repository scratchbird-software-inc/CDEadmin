/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Join builder (docs/ANALYTICS_JOB_MODEL.md, "Joins across connections"; mockup 23). A join runs on the local cache: every input must be a
 * cached or local datasource. The FirebirdSQL it runs is generated and shown, never typed.
 */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';
import {CARDINALITIES, JOIN_TYPES, joinFromState, joinInputs, joinOutputs, stateFromJoin} from './jobModel';

export function JoinDialog({open, job, datasource, onPreview, onSave, onClose, busy = false, error = ''}) {
  const inputs = useMemo(() => joinInputs(job), [job]);
  const [s, setS] = useState(() => stateFromJoin(null, job));
  const [sql, setSql] = useState({text: '', error: ''});
  const set = (key, value) => setS((cur) => ({...cur, [key]: value}));
  const named = (name) => inputs.find((d) => d.name === name);

  useEffect(() => { if (open) { setS(stateFromJoin(datasource, job)); setSql({text: '', error: ''}); } }, [open, datasource]); // eslint-disable-line react-hooks/exhaustive-deps

  const def = useMemo(() => joinFromState(s), [s]);
  const complete = s.name.trim() && s.left && s.right && s.left !== s.right && def.derived.joins[0].on.length && def.derived.select.length;
  useEffect(() => {
    if (!open || !complete) { setSql({text: '', error: ''}); return undefined; }
    let live = true;
    const timer = setTimeout(() => {
      onPreview(def).then((r) => { if (live) setSql({text: r.sql, error: ''}); }).catch((e) => { if (live) setSql({text: '', error: e.message}); });
    }, 250);
    return () => { live = false; clearTimeout(timer); };
  }, [open, def, complete]); // eslint-disable-line react-hooks/exhaustive-deps

  const pickSide = (key, name) => setS((cur) => {
    const next = {...cur, [key]: name, pairs: [{left: '', right: ''}]};
    next.outputs = joinOutputs(named(next.left), named(next.right));
    return next;
  });
  const columns = (name) => (named(name)?.columns || []).map((c) => ({value: c.name, label: c.name}));
  const setPair = (i, key, value) => setS((cur) => ({...cur, pairs: cur.pairs.map((p, k) => (k === i ? {...p, [key]: value} : p))}));
  const setOutput = (i, patch) => setS((cur) => ({...cur, outputs: cur.outputs.map((o, k) => (k === i ? {...o, ...patch} : o))}));
  const label = (d) => `${d.name} (${d.mode})`;

  return (
    <Dialog open={open} title={datasource ? `${gettext('Join')}: ${datasource.name}` : gettext('Join builder')} size="large" busy={busy}
      validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!complete || !!sql.error} onClick={() => onSave(def)}>
            {datasource ? gettext('Save datasource') : gettext('Create datasource')}
          </Button>
        </>
      )}>
      <Stack gap="standard">
        <Banner status="info">{gettext('A join runs on the local cache. Every input must be a cached or local datasource.')}</Banner>
        {inputs.length < 2 && <Banner status="warning">{gettext('Add at least two cached or local datasources with columns first.')}</Banner>}
        <TextField autoFocus required label={gettext('Name')} value={s.name} onChange={(e) => set('name', e.target.value)} />
        <Box sx={{display: 'flex', gap: 1}}>
          <Select label={gettext('Left')} value={s.left} onChange={(v) => pickSide('left', v)} options={inputs.map((d) => ({value: d.name, label: label(d)}))} />
          <Select label={gettext('Join type')} value={s.type} onChange={(v) => set('type', v)} options={JOIN_TYPES} />
          <Select label={gettext('Right')} value={s.right} onChange={(v) => pickSide('right', v)} options={inputs.map((d) => ({value: d.name, label: label(d)}))} />
        </Box>
        <Box>
          <Box sx={{fontWeight: 600, mb: 0.5}}>{gettext('On')}</Box>
          {s.pairs.map((p, i) => (
            <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'flex-end'}}>
              <Select label={`${s.left || gettext('Left')} ${gettext('column')}`} value={p.left} onChange={(v) => setPair(i, 'left', v)} options={columns(s.left)} />
              <Box sx={{pb: 1}}>=</Box>
              <Select label={`${s.right || gettext('Right')} ${gettext('column')}`} value={p.right} onChange={(v) => setPair(i, 'right', v)} options={columns(s.right)} />
              {s.pairs.length > 1 && <Button onClick={() => set('pairs', s.pairs.filter((_, k) => k !== i))}>{gettext('Remove')}</Button>}
            </Box>
          ))}
          <Button onClick={() => set('pairs', [...s.pairs, {left: '', right: ''}])}>{gettext('Add condition')}</Button>
        </Box>
        <Select label={gettext('Cardinality')} value={s.cardinality} onChange={(v) => set('cardinality', v)} options={CARDINALITIES}
          helperText={gettext('Declare it to be warned when the data repeats rows of the left side.')} />
        <Box>
          <Box sx={{fontWeight: 600, mb: 0.5}}>{gettext('Output columns')}</Box>
          <Box sx={{maxHeight: 180, overflow: 'auto'}}>
            {s.outputs.map((o, i) => (
              <Box key={`${o.source}.${o.column}`} sx={{display: 'flex', gap: 1, alignItems: 'center', fontSize: '0.8125rem'}}>
                <input type="checkbox" aria-label={`${o.source}.${o.column}`} checked={o.on} onChange={() => setOutput(i, {on: !o.on})} />
                <Box sx={{width: 160}}>{o.column}</Box><Box sx={{width: 140, color: 'var(--sr-text-muted)'}}>{o.source}</Box>
                <input type="text" aria-label={gettext('Name')} value={o.as} disabled={!o.on} onChange={(e) => setOutput(i, {as: e.target.value})} />
              </Box>
            ))}
          </Box>
        </Box>
        <Box>
          <Box sx={{fontWeight: 600, mb: 0.5}}>{gettext('Local query (FirebirdSQL)')}</Box>
          {sql.error ? <Banner status="error">{sql.error}</Banner>
            : <Box component="pre" sx={{margin: 0, padding: 1, background: 'var(--sr-surface-sunken, #f3f4f6)', fontSize: '0.75rem', overflow: 'auto', minHeight: 56}}>{sql.text || gettext('Generated from the join builder once it is complete.')}</Box>}
        </Box>
      </Stack>
    </Dialog>
  );
}

JoinDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, datasource: PropTypes.object, onPreview: PropTypes.func.isRequired, onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};
