/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// A text-sized button for the dashboard's links and cards: a real button element drawn from the Box primitive's styles, so the dashboard
// imports nothing from MUI (docs/en_US/ui_unified_design.rst rule 9). The design-system Button is a full-size control; these are inline.

import PropTypes from 'prop-types';
import {Box} from '../primitives/Layout';

const RESET = {background: 'none', border: 0, padding: 0, margin: 0, color: 'inherit', font: 'inherit', cursor: 'pointer', textAlign: 'inherit'};

export default function PlainButton({sx, style, disabled = false, children, ...rest}) {
  return <Box component="button" type="button" disabled={disabled} sx={sx}
    style={{...RESET, ...(disabled ? {cursor: 'default', opacity: 0.5} : {}), ...style}} {...rest}>{children}</Box>;
}

PlainButton.propTypes = {sx: PropTypes.object, style: PropTypes.object, disabled: PropTypes.bool, children: PropTypes.node};
