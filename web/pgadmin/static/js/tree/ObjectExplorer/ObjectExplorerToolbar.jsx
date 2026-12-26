/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import { useEffect, useState } from 'react';
import { usePgAdmin } from '../../PgAdminProvider';
import { Badge, Box } from '@mui/material';
import { QueryToolIcon, ViewDataIcon } from '../../components/ExternalIcon';
import TerminalRoundedIcon from '@mui/icons-material/TerminalRounded';
import SearchOutlinedIcon from '@mui/icons-material/SearchOutlined';
import FilterAltRoundedIcon from '@mui/icons-material/FilterAltRounded';
import StorageRoundedIcon from '@mui/icons-material/StorageRounded';
import { PgIconButton } from '../../components/Buttons';
import _ from 'lodash';
import PropTypes from 'prop-types';
import CustomPropTypes from '../../custom_prop_types';
import usePreferences from '../../../../preferences/static/js/store';
import gettext from 'sources/gettext';
import {treeKeys} from '../../cdeadmin_ui/commands/treeKeyProvider';
import {findRoleActions, isProviderNodeData} from '../../cdeadmin_ui/commands/KeyboardDispatcher';

function ToolbarButton({menuItem, ...props}) {
  const active = !(menuItem?.isDisabled??true);
  return (
    <PgIconButton title={menuItem?.label??''} {...props} size="xs" noBorder
      color={active ? 'primary' : 'default'}
      style={{border: 'none'}}
      disabled={!active} onClick={()=>menuItem?.callback()} />
  );
}
ToolbarButton.propTypes = {
  menuItem: PropTypes.object,
  icon: CustomPropTypes.children,
};

export default function ObjectExplorerToolbar() {
  const [menus, setMenus] = useState({
    'query_tool': undefined,
    'browse_data_context': undefined,
    'search_objects': undefined,
    'psql': undefined,
  });
  const browserPref = usePreferences().getPreferencesForModule('browser');
  const [hasFilters, setHasFilters] = useState(false);
  const [, setLocaleRev] = useState(0);
  const pgAdmin = usePgAdmin();

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const onLang = (ev) => setLocaleRev((prev) => ev?.detail?.revision ?? prev + 1);
    window.addEventListener('scratchrobin:language-changed', onLang);
    return () => window.removeEventListener('scratchrobin:language-changed', onLang);
  }, []);

  const checkMenuState = ()=>{
    // Owner direction 2026-11-06: View/Edit Data (All Rows, Filtered Rows)
    // became one top-level Browse data entry on the object menu.
    const mainMenus = pgAdmin?.Browser?.MainMenus || [];
    const objectMenus = mainMenus.
      find((m)=>(m.name=='object'))?.
      menuItems;

    const toolsMenus = mainMenus.
      find((m)=>(m.name=='tools'))?.
      menuItems;

    // A provider node searches through the action it declares; the inherited menu item knows nothing of it and
    // opened an empty "Search Objects - undefined" tab there.
    const selection = treeKeys.selected();
    const onProviderNode = selection && isProviderNodeData(selection.itemData);
    const providerSearch = onProviderNode ? (() => {
      const [action] = findRoleActions(treeKeys.actions(selection.itemData, selection.item), ['search_objects']);
      return {
        label: gettext('Search Objects...'),
        isDisabled: !action || action.enabled === false,
        callback: () => action?.execute?.(),
      };
    })() : null;

    setMenus({
      'query_tool': toolsMenus?.find((m)=>(m.name=='query_tool')),
      'browse_data_context': objectMenus?.find((m)=>(m.name=='browse_data_context_' + m.node)),
      'search_objects': providerSearch ?? toolsMenus?.find((m)=>(m.name=='search_objects')),
      'psql': toolsMenus?.find((m)=>(m.name=='psql'))
    });
  };

  useEffect(()=>{
    const deregister = pgAdmin.Browser.Events.on('pgadmin:enable-disable-menu-items', _.debounce(checkMenuState, 100));

    const deregisterFilter = pgAdmin.Browser.Events.on('pgadmin:object-explorer:filter:apply', (hasFilters)=>{
      setHasFilters(hasFilters);
    });
    checkMenuState();
    return ()=>{
      deregister?.();
      deregisterFilter?.();
    };
  }, []);

  return (
    <Box display="flex" alignItems="center" gap="6px" sx={{px: '4px'}}>
      <ToolbarButton icon={
        <Badge badgeContent=" " overlap="circular" variant='dot' color="success" invisible={!hasFilters}>
          <FilterAltRoundedIcon />
        </Badge>
      } menuItem={{
        label: gettext('Filter Objects'),
        isDisabled: false,
        callback: () => {
          pgAdmin.Browser.Events.trigger('pgadmin:object-explorer:filter:show');
        }
      }} id="filter-objects" isDropdown />
      <ToolbarButton icon={<QueryToolIcon />} menuItem={menus['query_tool']} shortcut={browserPref?.sub_menu_query_tool} />
      <ToolbarButton icon={<ViewDataIcon />} menuItem={menus['browse_data_context'] ??
          {label :gettext('Browse data')}}
      shortcut={browserPref?.sub_menu_view_data} />
      <ToolbarButton icon={<SearchOutlinedIcon style={{height: '1.4rem'}} />} menuItem={menus['search_objects']} shortcut={browserPref?.sub_menu_search_objects} />
      {!_.isUndefined(menus['psql']) && <ToolbarButton icon={<TerminalRoundedIcon style={{height: '1.4rem'}}/>} menuItem={menus['psql']} />}
      <ToolbarButton
        icon={<StorageRoundedIcon style={{height: '1.35rem'}} />}
        id="configure-database-engines"
        data-cdeadmin-qa-key="object-explorer-toolbar-engines"
        menuItem={{
          label: gettext('Database Engines (On / Off)'),
          isDisabled: false,
          callback: () => {
            if (typeof window !== 'undefined') {
              window.dispatchEvent(
                new CustomEvent('scratchrobin:open-preferences', {
                  detail: {mode: 'global', sectionId: 'engines:connectors'},
                })
              );
            }
          },
        }}
      />
    </Box>
  );
}
