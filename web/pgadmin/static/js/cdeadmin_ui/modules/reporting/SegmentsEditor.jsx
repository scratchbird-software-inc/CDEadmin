/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Text with fields (docs/REPORTING.md RP-TPL-01): a row of pieces, each plain text or a field picked from a list. A field is never typed as an
// expression; the choices are the template's parameters and a few facts about the report.

import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Button} from '../../primitives/Button';
import {Box} from '../../primitives/Layout';
import {Select} from '../../primitives/Choice';
import {fieldChoices} from './templateModel';

export default function SegmentsEditor({label, template, value, onChange, inRepeat = false, footer = false}) {
  const parts = value || [];
  const choices = fieldChoices(template, {inRepeat, footer});
  const set = (index, part) => onChange(parts.map((p, i) => (i === index ? part : p)));
  return (
    <Box role="group" aria-label={label} sx={{display: 'flex', flexDirection: 'column', gap: 0.5}}>
      <strong style={{fontSize: '0.8rem'}}>{label}</strong>
      {parts.map((part, i) => (
        <Box key={i} sx={{display: 'flex', gap: 1, alignItems: 'center'}}>
          {'text' in part ? (
            <>
              <input aria-label={`${label}: ${gettext('text')} ${i + 1}`} style={{flex: 1}} value={part.text}
                onChange={(event) => set(i, {...part, text: event.target.value})} />
              <label><input type="checkbox" aria-label={`${label}: ${gettext('bold')} ${i + 1}`} checked={Boolean(part.bold)}
                onChange={(event) => set(i, {...part, bold: event.target.checked || undefined})} /> {gettext('bold')}</label>
            </>
          ) : (
            <Select aria-label={`${label}: ${gettext('field')} ${i + 1}`} value={part.field} options={choices} onChange={(field) => set(i, {...part, field})} />
          )}
          <Button aria-label={`${label}: ${gettext('remove piece')} ${i + 1}`} onClick={() => onChange(parts.filter((_, j) => j !== i))}>{gettext('Remove')}</Button>
        </Box>
      ))}
      <Box sx={{display: 'flex', gap: 1}}>
        <Button aria-label={`${label}: ${gettext('add text')}`} onClick={() => onChange([...parts, {text: ''}])}>{gettext('Add text')}</Button>
        <Button aria-label={`${label}: ${gettext('add field')}`} onClick={() => onChange([...parts, {field: choices[0].value}])}>{gettext('Add field')}</Button>
      </Box>
    </Box>
  );
}

SegmentsEditor.propTypes = {label: PropTypes.string.isRequired, template: PropTypes.object.isRequired, value: PropTypes.array, onChange: PropTypes.func.isRequired,
  inRepeat: PropTypes.bool, footer: PropTypes.bool};
