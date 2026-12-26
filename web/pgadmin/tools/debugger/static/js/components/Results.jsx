/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////
import _ from 'lodash';
import { styled } from '@mui/material/styles';
import React, { useState } from 'react';

import Paper from '@mui/material/Paper';

import { DebuggerEventsContext } from './DebuggerComponent';
import gettext from 'sources/gettext';
import { DEBUGGER_EVENTS } from '../DebuggerConstants';
import Table from '../../../../../static/js/components/Table';

const StyledPaper = styled(Paper)(() => ({
  flexGrow: 1,
  minHeight: 0,
  overflow: 'auto',
}));

export function Results() {

  const eventBus = React.useContext(DebuggerEventsContext);
  const [resultData, setResultData] = useState([]);
  const [columns, setColumns] = useState([]);
  // The inputs the function was called with, so the result can be read against them. The last non-empty list is kept:
  // the debugger stops reporting parameters once the function has returned.
  const [params, setParams] = useState([]);
  React.useEffect(() => eventBus.registerListener(DEBUGGER_EVENTS.SET_PARAMETERS, (val) => {
    if(Array.isArray(val) && val.length > 0) setParams(val);
  }), []);
  React.useEffect(() => {
    eventBus.registerListener(DEBUGGER_EVENTS.SET_RESULTS, (columnsData, values) => {
      setResultData(values);
      setColumns(columnsData);
    });
  }, []);
  return (
    <StyledPaper variant="outlined" elevation={0}>
      <div data-test="debugger-result-params" style={{padding: '4px 8px', fontSize: '0.9em', opacity: 0.85}}>
        {params.length > 0
          ? <>{gettext('Called with')}: {params.map((p, i) => (
            <span key={p.name}>{i > 0 ? ', ' : ''}<strong>{p.name}</strong> = {String(p.value ?? 'NULL')}</span>
          ))}</>
          : gettext('Called without parameters')}
      </div>
      <Table>
        <thead>
          <tr key={_.uniqueId('c')}>
            {
              columns.map((col) => (
                <th key={col.name}>{col.name}</th>
              ))
            }
          </tr>
        </thead>
        <tbody>
          {resultData.map((row) => (
            <tr key={_.uniqueId('c')}>
              {
                columns.map((col) => (
                  <td key={_.uniqueId('c')}>{row[col.name]}</td>
                ))
              }
            </tr>
          ))}
        </tbody>
      </Table>
    </StyledPaper>
  );
}
