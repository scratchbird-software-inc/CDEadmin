/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/* A dashboard: displays of the job in a grid, with filters on columns of their datasources (docs/BI_JOB_MODEL.md). */

import {useEffect, useMemo, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {TextField} from '../../primitives/Field';
import {Select} from '../../primitives/Choice';
import {Dialog} from '../../overlays/Dialog';
import {dashboardColumns, dashboardFromState, stateFromDashboard} from './jobModel';

function toggle(list, value) {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

export function DashboardDialog({open, job, dashboard, onSave, onClose, busy = false, error = ''}) {
  const [s, setS] = useState(() => stateFromDashboard(null));
  const set = (key, value) => setS((cur) => ({...cur, [key]: value}));
  useEffect(() => { if (open) setS(stateFromDashboard(dashboard)); }, [open, dashboard]);
  const columns = useMemo(() => dashboardColumns(job, s.displays), [job, s.displays]);
  const chosen = s.filters.filter((c) => columns.includes(c));

  return (
    <Dialog open={open} title={dashboard ? `${gettext('Dashboard')}: ${dashboard.name}` : gettext('New dashboard')} size="medium" busy={busy}
      validationError={error} onClose={onClose}
      actions={(
        <>
          <Button disabled={busy} onClick={onClose}>{gettext('Cancel')}</Button>
          <Button intent="primary" loading={busy} disabled={!s.name.trim() || !s.displays.length}
            onClick={() => onSave(dashboardFromState({...s, filters: chosen}))}>{gettext('Save dashboard')}</Button>
        </>
      )}>
      <Stack gap="standard">
        <TextField autoFocus required label={gettext('Name')} value={s.name} onChange={(e) => set('name', e.target.value)} />
        <TextField label={gettext('Title')} value={s.title} onChange={(e) => set('title', e.target.value)} />
        <Select label={gettext('Columns')} value={String(s.columns)} onChange={(v) => set('columns', Number(v))}
          options={[1, 2, 3, 4].map((n) => ({value: String(n), label: String(n)}))} />
        <Box>
          <Box sx={{fontWeight: 600, mb: 0.5}}>{gettext('Displays shown')}</Box>
          {(job?.displays || []).map((d) => (
            <Box key={d.name} component="label" sx={{display: 'flex', gap: 1, alignItems: 'center', fontSize: '0.8125rem'}}>
              <input type="checkbox" checked={s.displays.includes(d.name)} onChange={() => set('displays', toggle(s.displays, d.name))} />
              {d.name}
            </Box>
          ))}
          {!(job?.displays || []).length && <Box sx={{fontSize: '0.8125rem'}}>{gettext('Add a display to the job first.')}</Box>}
        </Box>
        {columns.length > 0 && (
          <Box>
            <Box sx={{fontWeight: 600, mb: 0.5}}>{gettext('Filters')}</Box>
            {columns.map((c) => (
              <Box key={c} component="label" sx={{display: 'flex', gap: 1, alignItems: 'center', fontSize: '0.8125rem'}}>
                <input type="checkbox" checked={chosen.includes(c)} onChange={() => set('filters', toggle(s.filters, c))} />
                {c}
              </Box>
            ))}
          </Box>
        )}
      </Stack>
    </Dialog>
  );
}

DashboardDialog.propTypes = {
  open: PropTypes.bool, job: PropTypes.object, dashboard: PropTypes.object, onSave: PropTypes.func.isRequired,
  onClose: PropTypes.func.isRequired, busy: PropTypes.bool, error: PropTypes.string,
};
