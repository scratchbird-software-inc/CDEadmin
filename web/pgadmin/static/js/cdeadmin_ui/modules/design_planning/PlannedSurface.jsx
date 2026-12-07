/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The page for a Design & Planning surface that is not built (docs/DESIGN_PLANNING.md DP-D9): the shared status page with this module's data.

import PropTypes from 'prop-types';
import StatusPage from '../../shell/home/StatusPage';
import {plannedSurface} from './plannedSurfaces';
import {designSelection} from './designSelection';

export default function PlannedSurface({id}) {
  return <StatusPage surface={plannedSurface(id)} testId={`planned-${id}`} onHome={() => designSelection.home()} />;
}

PlannedSurface.propTypes = {id: PropTypes.string.isRequired};
