/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Where a part of a job is used, and what changed from the earlier revision (docs/ANALYTICS_MODULE.md AN-DASH-16, AN-VER-05, AN-VER-06). Both
 * read the job as the person may read it, so a viewer sees no more of an earlier revision than of the current one.
 */

import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Stack} from '../../primitives/Layout';
import {Box} from './BiBox';
import {Button} from '../../primitives/Button';
import {Dialog} from '../../overlays/Dialog';
import {Banner} from '../../feedback/Indicators';

const cell = {padding: '3px 8px', borderBottom: '1px solid var(--sr-border-subtle)', textAlign: 'left', fontSize: '0.8125rem'};
const hint = {fontSize: '0.75rem', color: 'var(--sr-text-muted)'};

export function UsageDialog({open, usage, onClose, error = ''}) {
  return (
    <Dialog open={open} title={usage ? `${gettext('Where used')}: ${usage.name}` : gettext('Where used')} size="medium" validationError={error} onClose={onClose}
      actions={<Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>}>
      {usage && (
        <Stack gap="standard">
          {usage.used_by.length === 0 && <Banner status="info">{`${gettext('Nothing uses this')} ${usage.kind}. ${gettext('It can be removed without changing anything else.')}`}</Banner>}
          {usage.used_by.length > 0 && (
            <Box component="table" aria-label={gettext('Used by')} sx={{width: '100%', borderCollapse: 'collapse'}}>
              <thead><tr>{[gettext('Kind'), gettext('Name'), gettext('How')].map((h) => <th key={h} style={cell}>{h}</th>)}</tr></thead>
              <tbody>{usage.used_by.map((u, i) => <tr key={i}><td style={cell}>{u.kind}</td><td style={cell}><b>{u.name}</b></td><td style={cell}>{u.how}</td></tr>)}</tbody>
            </Box>
          )}
        </Stack>
      )}
    </Dialog>
  );
}
UsageDialog.propTypes = {open: PropTypes.bool, usage: PropTypes.object, onClose: PropTypes.func.isRequired, error: PropTypes.string};

const PARTS = [['datasources', gettext('Datasources')], ['displays', gettext('Displays')], ['dashboards', gettext('Dashboards')]];

export function CompareDialog({open, diff, onClose, error = ''}) {
  return (
    <Dialog open={open} title={gettext('Changes from the earlier revision')} size="medium" validationError={error} onClose={onClose}
      actions={<Button intent="primary" onClick={onClose}>{gettext('Close')}</Button>}>
      {diff && (
        <Stack gap="standard">
          <Box sx={hint}>{`${gettext('Revision')} ${diff.old.revision} → ${diff.new.revision}`}</Box>
          {diff.identical && <Banner status="info">{gettext('The two revisions have the same content.')}</Banner>}
          {diff.job.length > 0 && <Box>{`${gettext('The job changed')}: ${diff.job.join(', ')}`}</Box>}
          {diff.parameters_changed && <Box>{gettext('The parameters changed.')}</Box>}
          {PARTS.map(([key, label]) => {
            const part = diff[key];
            if (!part.added.length && !part.removed.length && !part.changed.length) return null;
            return (
              <Box key={key} role="group" aria-label={label}>
                <Box sx={{fontWeight: 600}}>{label}</Box>
                {part.added.map((n) => <Box key={`a${n}`}>{`+ ${n} (${gettext('added')})`}</Box>)}
                {part.removed.map((n) => <Box key={`r${n}`}>{`− ${n} (${gettext('removed')})`}</Box>)}
                {part.changed.map((c) => <Box key={`c${c.name}`}>{`~ ${c.name} (${gettext('changed')}: ${c.keys.join(', ')})`}</Box>)}
              </Box>
            );
          })}
        </Stack>
      )}
    </Dialog>
  );
}
CompareDialog.propTypes = {open: PropTypes.bool, diff: PropTypes.object, onClose: PropTypes.func.isRequired, error: PropTypes.string};
