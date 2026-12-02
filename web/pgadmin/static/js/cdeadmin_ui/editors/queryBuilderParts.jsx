/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* Small pieces shared by the query builder's forms (the dialog, the expression editors and the windows panel). */

import PropTypes from 'prop-types';
import {Box} from '../primitives/Layout';
import {Button} from '../primitives/Button';
import {Select} from '../primitives/Choice';
import {available, unavailableReason} from './sqlBuilderModel';

export function replaceAt(list, index, value) {
  return list.map((item, position) => position === index ? value : item);
}

export function removeAt(list, index) {
  return list.filter((_item, position) => position !== index);
}

/* A menu choice the connection lacks: disabled, and labelled with the
 * reason. */
export function gated(options, id, label) {
  return available(options, id) ? {disabled: false, label} :
    {disabled: true, label: `${label} (${unavailableReason(options, id)})`};
}

/* A field the connection lacks: disabled, with the reason as helper text. */
export function gatedField(options, id) {
  return available(options, id) ? {disabled: false} :
    {disabled: true, helperText: unavailableReason(options, id)};
}

export function Section({title, children}) {
  return <Box component="fieldset" sx={{border: '1px solid', borderColor: 'divider', m: 0, mb: 1,
    p: 1, display: 'grid', gap: 1, minWidth: 0}}>
    <Box component="legend" sx={{px: 0.5, fontWeight: 600}}>{title}</Box>
    {children}
  </Box>;
}
Section.propTypes = {title: PropTypes.node, children: PropTypes.node};

export function Row({children}) {
  return <Box sx={{display: 'flex', gap: 1, alignItems: 'center', flexWrap: 'wrap',
    '& > .MuiFormControl-root': {minWidth: 140}}}>{children}</Box>;
}
Row.propTypes = {children: PropTypes.node};

export function GatedButton({options, option, onClick, children, disabled=false}) {
  const reason = option ? unavailableReason(options, option) : '';
  return <Button size="small" disabled={disabled || Boolean(reason)} onClick={onClick}
    title={reason || undefined}>{children}{reason ? ` (${reason})` : ''}</Button>;
}
GatedButton.propTypes = {options: PropTypes.object, option: PropTypes.string,
  onClick: PropTypes.func, children: PropTypes.node, disabled: PropTypes.bool};

/* A chosen value the sources no longer offer (an alias or CTE was renamed)
 * stays visible, marked, so the form never hides what it will write. */
export function withStale(choices, values, describe) {
  const stale = values.filter((value) => value && !choices.some((item) => item.value === value));
  return [...choices, ...stale.map((value) => ({value, label: `${describe(value)} (no longer available)`}))];
}

export function refLabel(value) {
  try {
    return JSON.parse(value).join('.');
  } catch {
    return value;
  }
}

export function ColumnPicker({label, value, choices, onChange, disabled=false, helperText, allowEmpty=false}) {
  const baseChoices = allowEmpty ? [{value: '', label: 'None'}, ...choices] : choices;
  return <Select size="small" label={label} value={value} disabled={disabled}
    helperText={helperText} options={withStale(baseChoices, [value], refLabel)} onChange={onChange} />;
}

ColumnPicker.propTypes = {label: PropTypes.string, value: PropTypes.string, choices: PropTypes.array,
  onChange: PropTypes.func, disabled: PropTypes.bool, helperText: PropTypes.node, allowEmpty: PropTypes.bool};
