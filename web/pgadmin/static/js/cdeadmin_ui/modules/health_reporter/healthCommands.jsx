/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The commands the Health Reporter screens offer the icon bar and menus; the bus itself is shared (../shared/commandBus.jsx).

import {createCommandBus} from '../shared/commandBus';

const bus = createCommandBus();
export const healthCommands = bus.commands;
export const useHealthCommands = bus.useCommands;
export const CommandBinder = bus.CommandBinder;
