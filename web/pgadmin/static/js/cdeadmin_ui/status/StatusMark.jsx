/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import PropTypes from 'prop-types';
import {Box} from '@mui/material';
import {flagMark, statusMark} from './statusVocabulary';

const TONE_COLOR = {
  ok: 'success.main',
  warn: 'warning.main',
  bad: 'error.main',
  unknown: 'text.secondary',
  neutral: 'text.secondary',
  dim: 'text.disabled',
};

// Dashed outline for states Studio cannot confirm and for planned things; a
// solid outline for confirmed states. The word is always shown beside the glyph
// (rule 3 of the vocabulary): colour is never the only signal.
const DASHED = new Set(['unknown', 'not_checked', 'stale', 'checks_off', 'planned']);

function Mark({glyph, word, tone, dashed, detail}) {
  return <Box
    component="span"
    sx={{
      display: 'inline-flex', alignItems: 'center', gap: 0.5,
      px: 0.75, border: '1px solid',
      borderStyle: dashed ? 'dashed' : 'solid',
      borderColor: TONE_COLOR[tone], borderRadius: 999,
      color: TONE_COLOR[tone], fontSize: '0.8em', lineHeight: 1.6,
    }}
  >
    <Box component="span" aria-hidden="true" sx={{fontWeight: 700}}>{glyph}</Box>
    <Box component="span">{detail ? `${word}: ${detail}` : word}</Box>
  </Box>;
}

Mark.propTypes = {
  glyph: PropTypes.string.isRequired,
  word: PropTypes.string.isRequired,
  tone: PropTypes.string.isRequired,
  dashed: PropTypes.bool,
  detail: PropTypes.node,
};

// <StatusMark state="warning" /> or <StatusMark state="failed" kind="host"
// flags={['acknowledged']} detail="not heard since 17:40" />
export function StatusMark({state, kind = 'service', flags = [], detail}) {
  const mark = statusMark(state, {kind});
  return <Box component="span" sx={{display: 'inline-flex', gap: 0.5, flexWrap: 'wrap'}}>
    <Mark glyph={mark.glyph} word={mark.word} tone={mark.tone}
      dashed={DASHED.has(mark.id)} detail={detail} />
    {flags.map((id) => {
      const flag = flagMark(id);
      return flag ? <Mark key={id} glyph={flag.glyph} word={flag.word}
        tone={flag.tone} /> : null;
    })}
  </Box>;
}

StatusMark.propTypes = {
  state: PropTypes.string.isRequired,
  kind: PropTypes.oneOf(['service', 'host']),
  flags: PropTypes.arrayOf(PropTypes.string),
  detail: PropTypes.node,
};
