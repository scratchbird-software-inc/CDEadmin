/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useEffect, useMemo, useRef, useState} from 'react';
import PropTypes from 'prop-types';
import gettext from 'sources/gettext';
import {Banner} from '../../feedback/Indicators';
import {DDNViewerSurface} from './DDNViewerSurface';
import {DesignStoreClient} from './sharedDesignLibrary.js';

const TYPING = 200;                          // milliseconds without a change before a changed figure is asked for

/** A figure the host makes from data the screen already shows: its notation workspace, null when there is nothing to draw, undefined until it is known. */
export function useHostFigure(name, data, suppliedClient = null) {
  const client = useMemo(() => suppliedClient || new DesignStoreClient(), [suppliedClient]);
  const wanted = useMemo(() => (data === null ? null : JSON.stringify(data)), [data]);
  const [state, setState] = useState({workspace: undefined, error: ''});
  const asked = useRef(false);

  useEffect(() => {
    if(wanted === null) {
      setState({workspace: null, error: ''});
      return undefined;
    }
    let current = true;
    const ask = async () => {
      asked.current = true;
      try {
        const answer = await client.makeFigure(name, JSON.parse(wanted));
        if(current) setState({workspace: answer?.workspace || null, error: ''});
      } catch(failure) {
        if(current) setState({workspace: undefined, error: failure?.message || gettext('The server could not draw this diagram.')});
      }
    };
    const timer = asked.current ? setTimeout(ask, TYPING) : null;
    if(timer === null) ask();
    return () => {current = false; clearTimeout(timer);};
  }, [client, name, wanted]);
  return state;
}

/** Shows such a figure; `empty` is shown when there is nothing to draw. */
export function HostFigure({name, data, empty = null, presentation = true, client = null}) {
  const {workspace, error} = useHostFigure(name, data, client);
  if(error) return <Banner status="error">{error}</Banner>;
  if(workspace === null) return empty;
  return workspace ? <DDNViewerSurface snapshot={workspace} presentation={presentation} /> : null;
}

HostFigure.propTypes = {
  name: PropTypes.string.isRequired,
  data: PropTypes.object,
  empty: PropTypes.node,
  presentation: PropTypes.bool,
  client: PropTypes.object,
};
