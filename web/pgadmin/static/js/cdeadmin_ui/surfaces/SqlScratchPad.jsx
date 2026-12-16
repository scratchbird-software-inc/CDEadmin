/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Scratch Pad: free text beside the query (data_navigator_surfaces.rst SCR-01..SCR-03). Held in the browser session for this tab only. */

import PropTypes from 'prop-types';
import {useEffect, useState} from 'react';
import gettext from 'sources/gettext';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {TextArea} from '../primitives/Field';

const PREFIX = 'scratchrobin.sql-scratch.';

function read(key) {
  try { return window.sessionStorage.getItem(PREFIX + key) || ''; } catch { return ''; }
}
function write(key, text) {
  try {
    if (text) window.sessionStorage.setItem(PREFIX + key, text); else window.sessionStorage.removeItem(PREFIX + key);
  } catch { /* storage unavailable: the pad still works for this view */ }
}

/** ``storageKey`` names the open editor tab. */
export default function SqlScratchPad({storageKey, onInsert, onReplace, onSaveSnippet}) {
  const [text, setText] = useState(() => read(storageKey));
  useEffect(() => { setText(read(storageKey)); }, [storageKey]);
  const change = (value) => { setText(value); write(storageKey, value); };
  const has = text.trim().length > 0;
  return <Box data-cdeadmin-qa-key="sql-surface-scratch" sx={{p: 1.5, display: 'grid', gap: 1}}>
    <strong>{gettext('Scratch Pad')}</strong>
    <div style={{fontSize: '0.74rem', opacity: 0.75}}>
      {gettext('Notes and fragments for this editor tab. They are not run, are not sent anywhere, and are discarded when the tab closes.')}
    </div>
    <TextArea rows={14} value={text} onChange={(e) => change(e.target.value)} aria-label={gettext('Scratch Pad')} />
    <div style={{display: 'flex', gap: 6, flexWrap: 'wrap'}}>
      <Button size="small" disabled={!has} onClick={() => onInsert(text)}>{gettext('Insert at cursor')}</Button>
      <Button size="small" disabled={!has} onClick={() => onReplace(text)}>{gettext('Replace query')}</Button>
      <Button size="small" disabled={!has} onClick={() => onSaveSnippet(text)}>{gettext('Save as snippet')}</Button>
      <Button size="small" disabled={!has} onClick={() => change('')}>{gettext('Clear')}</Button>
    </div>
  </Box>;
}

SqlScratchPad.propTypes = {storageKey: PropTypes.string.isRequired, onInsert: PropTypes.func.isRequired,
  onReplace: PropTypes.func.isRequired, onSaveSnippet: PropTypes.func.isRequired};
