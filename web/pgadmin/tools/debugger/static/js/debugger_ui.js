///////////////////////////////////////////////////////////////
////
//// CDEadmin - Multi-engine Database Administration
////
//// Copyright (C) 2013 - 2026, The pgAdmin Development Team
//// This software is released under the PostgreSQL Licence
////
////////////////////////////////////////////////////////////////


import gettext from 'sources/gettext';
import pgAdmin from 'sources/pgadmin';
import DebuggerArgumentComponent from './components/DebuggerArgumentComponent';
import { legacyNodeData } from 'sources/tree/tree_utils';

export default class FunctionArguments {

  show(debugInfo, restartDebug, isEdbProc, transId) {
    let t = pgAdmin.Browser.tree,
      i = t.selected(),
      // A provider-tree item stands for an inherited node (G10); the argument
      // dialog branches on the inherited type.
      d = i ? legacyNodeData(t.itemData(i)) : undefined;

    if (!d)
      return;

    let treeInfo = t.getTreeNodeHierarchy(i);
    // Render Debugger argument component
    pgAdmin.Browser.notifier.showModal(gettext('Debugger'), (closeModal) => {
      return <DebuggerArgumentComponent closeModal={closeModal} debuggerInfo={debugInfo} restartDebug={restartDebug} isEdbProc={isEdbProc} transId={transId} pgTreeInfo={treeInfo} pgData={d}></DebuggerArgumentComponent>;
    }, { isFullScreen: false, isResizeable: true, showFullScreen: true, isFullWidth: true, dialogWidth: pgAdmin.Browser.stdW.md, dialogHeight: pgAdmin.Browser.stdH.md, id:'id-debugger'});
  }
}
