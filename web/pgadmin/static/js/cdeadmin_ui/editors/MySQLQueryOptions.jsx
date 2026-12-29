import PropTypes from 'prop-types';
import {Banner} from '../feedback/Indicators';
import {Box} from '../primitives/Layout';

const CELL = {padding: '4px 8px', textAlign: 'left', borderBottom: '1px solid var(--sr-border-subtle)'};
const CELL_HEAD = {...CELL, fontWeight: 'normal'};

export default function MySQLQueryOptions({transaction, engine='mysql'}) {
  const title = engine === 'mariadb' ? 'MariaDB' : 'MySQL';
  const native = transaction?.provider_payload;
  const observedBoolean = value => typeof value === 'boolean' ? (value ? 'On' : 'Off') : 'Not observed';
  return <Box aria-label={`${title} query options`}>
    <Box component="table" aria-label={`${title} session observation`} sx={{maxWidth: 520, width: '100%', borderCollapse: 'collapse'}}>
      <tbody>
        <tr><Box component="th" scope="row" sx={CELL_HEAD}>Session state</Box><Box component="td" sx={CELL}>{native?.state || 'Not observed'}</Box></tr>
        <tr><Box component="th" scope="row" sx={CELL_HEAD}>Autocommit (observed)</Box><Box component="td" sx={CELL}>{observedBoolean(native?.autocommit)}</Box></tr>
        <tr><Box component="th" scope="row" sx={CELL_HEAD}>In transaction (observed)</Box><Box component="td" sx={CELL}>{observedBoolean(native?.in_transaction)}</Box></tr>
      </tbody>
    </Box>
    <Box sx={{py: 0.5}}>Use the transaction-state toolbar button to refresh this observation. Values describe that observation, not a guarantee about later statements.</Box>
    <Banner status="info">{title} DDL can implicitly commit. Rollback does not undo changes to nontransactional tables. {engine === 'mariadb' ? 'ANALYZE FORMAT=JSON executes the statement; EXPLAIN FORMAT=JSON requests its plan.' : 'EXPLAIN ANALYZE executes the statement; JSON EXPLAIN requests its plan.'}</Banner>
    <Box sx={{py: 0.5}}>Parameters use {engine === 'mariadb' ? '? or %s' : '%s'} with an ordered JSON array, or %(name)s with a JSON object. Script parsing and delimiters use the {title} language binding.</Box>
  </Box>;
}
MySQLQueryOptions.propTypes = {engine: PropTypes.oneOf(['mysql', 'mariadb']), transaction: PropTypes.object};
