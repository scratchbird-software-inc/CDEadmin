/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The commands the Project Manager screens offer the icon bar and menus (docs/UI_PROJECT_MANAGER_SCREENS.md); the bus itself is shared (../shared/commandBus.jsx).

import {createCommandBus} from '../shared/commandBus';

const bus = createCommandBus();
export const pmCommands = bus.commands;
export const usePmCommands = bus.useCommands;
export const CommandBinder = bus.CommandBinder;
