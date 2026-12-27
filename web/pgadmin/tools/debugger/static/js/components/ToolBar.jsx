/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import { useCallback, useContext, useEffect, useRef, useState } from 'react';

import { styled } from '@mui/material/styles';

import { Box } from '@mui/material';
import FormatIndentIncreaseIcon from '@mui/icons-material/FormatIndentIncrease';
import FormatIndentDecreaseIcon from '@mui/icons-material/FormatIndentDecrease';
import PlayCircleFilledWhiteIcon from '@mui/icons-material/PlayCircleFilledWhite';
import FiberManualRecordIcon from '@mui/icons-material/FiberManualRecord';
import NotInterestedIcon from '@mui/icons-material/NotInterested';
import StopRoundedIcon from '@mui/icons-material/StopRounded';
import HelpIcon from '@mui/icons-material/HelpRounded';
import RotateLeftRoundedIcon from '@mui/icons-material/RotateLeftRounded';

import gettext from 'sources/gettext';
import url_for from 'sources/url_for';

import { PgButtonGroup, PgIconButton } from '../../../../../static/js/components/Buttons';
import { DebuggerContext, DebuggerEventsContext } from './DebuggerComponent';
import { DEBUGGER_EVENTS, MENUS, PANELS } from '../DebuggerConstants';
import { registerToolKeys } from '../../../../../static/js/cdeadmin_ui/commands/toolKeys';
import { clearToolBar, hostedByShell, installToolBarBridge, publishToolBar } from '../../../../../static/js/cdeadmin_ui/commands/toolBarBridge';



// The panels of the lower area, in the order of the icon bar. The shell's icon bar chooses between them (the panel
// tab strip is hidden when the debugger runs inside the shell).
const LOWER_PANELS = [
  {id: PANELS.PARAMETERS, key: 'parameters', label: () => gettext('Parameters'), icon: 'action.debug_parameters_panel'},
  {id: PANELS.LOCAL_VARIABLES, key: 'local_variables', label: () => gettext('Local Variables'), icon: 'action.debug_variables_panel'},
  {id: PANELS.MESSAGES, key: 'messages', label: () => gettext('Messages'), icon: 'action.debug_messages_panel'},
  {id: PANELS.RESULTS, key: 'result', label: () => gettext('Result'), icon: 'action.debug_result_panel'},
  {id: PANELS.STACK, key: 'stack', label: () => gettext('Stack'), icon: 'action.debug_stack_panel'},
];

const StyledBox = styled(Box)(({theme}) => ({
  padding: '2px 4px',
  display: 'flex',
  alignItems: 'center',
  gap: '4px',
  backgroundColor: theme.otherVars.editorToolbarBg,
  flexWrap: 'wrap',
  ...theme.mixins.panelBorder.bottom,
}));

export function ToolBar() {

  const debuggerCtx = useContext(DebuggerContext);
  const eventBus = useContext(DebuggerEventsContext);
  let preferences = debuggerCtx.preferences.debugger;

  // JS not allowing to use constants as key hence unable to use MENUS constants,
  // If required any changes in key update MENUS constans as well form DebuggerConstans file.
  const [buttonsDisabled, setButtonsDisabled] = useState({
    [MENUS.STOP]: true,
    [MENUS.CLEAR_ALL_BREAKPOINT]: true,
    [MENUS.TOGGLE_BREAKPOINT]: true,
    [MENUS.START]: true,
    [MENUS.STEPOVER]: true,
    [MENUS.STEPINTO]: true,
  });

  const [activePanel, setActivePanel] = useState(PANELS.PARAMETERS);
  const showPanel = useCallback((id) => {
    setActivePanel(id);
    eventBus.fireEvent(DEBUGGER_EVENTS.FOCUS_PANEL, id);
  }, []);
  useEffect(() => eventBus.registerListener(DEBUGGER_EVENTS.FOCUS_PANEL, (id) => setActivePanel(id)), []);

  const setDisableButton = useCallback((name, disable = true) => {
    setButtonsDisabled((prev) => ({ ...prev, [name]: disable }));
  }, []);

  const clearAllBreakpoint = useCallback(() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_CLEAR_ALL_BREAKPOINTS);
  }, []);

  const toggleBreakpoint = useCallback(() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_TOGGLE_BREAKPOINTS);
  }, []);

  const stop = useCallback(() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_STOP_DEBUGGING);
  });

  const continueDebugger = useCallback(() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_CONTINUE_DEBUGGING);
  });


  const stepOverDebugger = useCallback(() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_STEPOVER_DEBUGGING);
  });

  const stepInTODebugger = useCallback(() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_STEINTO_DEBUGGING);
  });

  const onHelpClick=()=>{
    let url = url_for('help.static', {'filename': 'debugger.html'});
    window.open(url, 'pgadmin_help');
  };

  const onResetLayout=() => {
    eventBus.fireEvent(DEBUGGER_EVENTS.TRIGGER_RESET_LAYOUT);
  };

  useEffect(() => {
    eventBus.registerListener(DEBUGGER_EVENTS.DISABLE_MENU, () => {
      setDisableButton(MENUS.START, true);
      setDisableButton(MENUS.STEPINTO, true);
      setDisableButton(MENUS.STEPOVER, true);
      setDisableButton(MENUS.CLEAR_ALL_BREAKPOINT, true);
      setDisableButton(MENUS.TOGGLE_BREAKPOINT, true);
      setDisableButton(MENUS.STOP, true);
    });

    eventBus.registerListener(DEBUGGER_EVENTS.ENABLE_MENU, () => {
      setDisableButton(MENUS.START, false);
      setDisableButton(MENUS.STEPINTO, false);
      setDisableButton(MENUS.STEPOVER, false);
      setDisableButton(MENUS.CLEAR_ALL_BREAKPOINT, false);
      setDisableButton(MENUS.TOGGLE_BREAKPOINT, false);
      setDisableButton(MENUS.STOP, false);
    });

    eventBus.registerListener(DEBUGGER_EVENTS.ENABLE_SPECIFIC_MENU, (key) => {
      setDisableButton(key, false);
    });
  }, []);


  /*
   * Keys come from the shared key table (ui_descriptors/keybindings.json), not from the debugger's own preferences:
   * the keyboard dispatcher runs these commands while the debugger is open and its panel has focus.
   */
  const live = useRef({});
  live.current = {activePanel, showPanel, buttonsDisabled, stepInTODebugger, stepOverDebugger, continueDebugger, toggleBreakpoint, clearAllBreakpoint, stop};
  useEffect(() => {
    const ready = (menu) => () => !live.current.buttonsDisabled[menu];
    const dock = () => debuggerCtx.containerRef?.current;
    return registerToolKeys('debugger', {
      start: {run: () => live.current.continueDebugger(), enabled: ready(MENUS.START)},
      stop: {run: () => live.current.stop(), enabled: ready(MENUS.STOP)},
      step_into: {run: () => live.current.stepInTODebugger(), enabled: ready(MENUS.STEPINTO)},
      step_over: {run: () => live.current.stepOverDebugger(), enabled: ready(MENUS.STEPOVER)},
      toggle_breakpoint: {run: () => live.current.toggleBreakpoint(), enabled: ready(MENUS.TOGGLE_BREAKPOINT)},
      clear_breakpoints: {run: () => live.current.clearAllBreakpoint(), enabled: ready(MENUS.CLEAR_ALL_BREAKPOINT)},
      // Next panel of the lower area, wrapping round.
      switch_panel: {
        run: () => {
          const at = LOWER_PANELS.findIndex((panel) => panel.id === live.current.activePanel);
          live.current.showPanel(LOWER_PANELS[(at + 1) % LOWER_PANELS.length].id);
        },
      },
      // The Parameters panel holds the editable values: show it and put the cursor in the first one.
      edit_grid_values: {
        run: () => {
          live.current.showPanel(PANELS.PARAMETERS);
          setTimeout(() => dock()?.querySelector('.dock-panel .dock-content input, .dock-panel .dock-content textarea')?.focus(), 50);
        },
      },
    });
  }, []);

  /*
   * Inside the project shell the buttons live in the tab's icon bar (the shell reads them from here, ToolBarHost);
   * only a debugger opened in a window of its own keeps the buttons in its panel.
   */
  const inShell = hostedByShell();
  useEffect(() => {
    installToolBarBridge();
    const off = (menu) => buttonsDisabled[menu];
    const commands = {
      step_into: () => live.current.stepInTODebugger(),
      step_over: () => live.current.stepOverDebugger(),
      start: () => live.current.continueDebugger(),
      toggle_breakpoint: () => live.current.toggleBreakpoint(),
      clear_breakpoints: () => live.current.clearAllBreakpoint(),
      stop: () => live.current.stop(),
      help: onHelpClick,
      reset_layout: onResetLayout,
      ...Object.fromEntries(LOWER_PANELS.map((panel) => [`panel_${panel.key}`, () => live.current.showPanel(panel.id)])),
    };
    const spec = {
      groups: [
        {id: 'run', label: gettext('Run'), items: [
          {id: 'start', label: gettext('Continue/Start'), icon: 'action.debug_continue', enabled: !off(MENUS.START)},
          {id: 'step_into', label: gettext('Step into'), icon: 'action.debug_step_into', enabled: !off(MENUS.STEPINTO)},
          {id: 'step_over', label: gettext('Step over'), icon: 'action.debug_step_over', enabled: !off(MENUS.STEPOVER)},
          {id: 'stop', label: gettext('Stop'), icon: 'action.debug_stop', enabled: !off(MENUS.STOP)},
        ]},
        {id: 'breakpoints', label: gettext('Breakpoints'), items: [
          {id: 'toggle_breakpoint', label: gettext('Toggle breakpoint'), icon: 'action.debug_toggle_breakpoint', enabled: !off(MENUS.TOGGLE_BREAKPOINT)},
          {id: 'clear_breakpoints', label: gettext('Clear all breakpoints'), icon: 'action.debug_clear_breakpoints', enabled: !off(MENUS.CLEAR_ALL_BREAKPOINT)},
        ]},
        {id: 'panels', label: gettext('Panels'), items: LOWER_PANELS.map((panel) => (
          {id: `panel_${panel.key}`, label: panel.label(), icon: panel.icon, enabled: true, checked: activePanel === panel.id}
        ))},
        {id: 'view', label: gettext('View'), items: [
          {id: 'reset_layout', label: gettext('Reset layout'), icon: 'action.reset_layout', enabled: true},
          {id: 'help', label: gettext('Help'), icon: 'action.help', enabled: true},
        ]},
      ],
      run: (id) => commands[id]?.(),
    };
    publishToolBar(spec);
    return () => clearToolBar(spec);
  }, [buttonsDisabled, activePanel]);

  if(inShell) return null;

  return (
    <StyledBox>
      <PgButtonGroup size="small">
        <PgIconButton data-test='step-in' title={gettext('Step into')} disabled={buttonsDisabled[MENUS.STEPINTO]} icon={<FormatIndentIncreaseIcon />} onClick={() => { stepInTODebugger(); }}
          shortcut={preferences?.btn_step_into} />
        <PgIconButton data-test='step-over' title={gettext('Step over')} disabled={buttonsDisabled[MENUS.STEPOVER]} icon={<FormatIndentDecreaseIcon />} onClick={() => { stepOverDebugger(); }}
          shortcut={preferences?.btn_step_over} />
        <PgIconButton data-test='debugger-contiue' title={gettext('Continue/Start')} disabled={buttonsDisabled[MENUS.START]} icon={<PlayCircleFilledWhiteIcon />} onClick={() => { continueDebugger(); }}
          shortcut={preferences?.btn_start} />
      </PgButtonGroup>
      <PgButtonGroup size="small">
        <PgIconButton data-test='toggle-breakpoint' title={gettext('Toggle breakpoint')} disabled={buttonsDisabled[MENUS.TOGGLE_BREAKPOINT]} icon={<FiberManualRecordIcon style={{height: '2rem'}} />}
          shortcut={preferences?.btn_toggle_breakpoint} onClick={() => { toggleBreakpoint(); }} />
        <PgIconButton data-test='clear-breakpoint' title={gettext('Clear all breakpoints')} disabled={buttonsDisabled[MENUS.CLEAR_ALL_BREAKPOINT]} icon={<NotInterestedIcon />}
          shortcut={preferences?.btn_clear_breakpoints} onClick={() => {
            clearAllBreakpoint();
          }} />
      </PgButtonGroup>
      <PgButtonGroup size="small">
        <PgIconButton data-test='stop-debugger' title={gettext('Stop')} icon={<StopRoundedIcon style={{height: '2rem'}} />} disabled={buttonsDisabled[MENUS.STOP]} onClick={() => { stop(); }}
          shortcut={preferences?.btn_stop} />
      </PgButtonGroup>
      <PgButtonGroup size="small">
        <PgIconButton data-test='debugger-help' title={gettext('Help')} icon={<HelpIcon />} onClick={onHelpClick} />
      </PgButtonGroup>
      <PgButtonGroup size="small" variant="text" style={{marginLeft: 'auto'}}>
        <PgIconButton title={gettext('Reset layout')} icon={<RotateLeftRoundedIcon />}
          onClick={onResetLayout} />
      </PgButtonGroup>
    </StyledBox>
  );
}