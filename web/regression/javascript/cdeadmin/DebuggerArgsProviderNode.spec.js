/**
 * G10: the debugger argument dialog branched on the raw tree item type, so
 * on a provider-tree function (type `cde_resource`) it built no URL and said
 * "Unable to fetch the arguments from the server". It now receives the
 * inherited node the item stands for.
 */
import pgAdmin from 'sources/pgadmin';
import FunctionArguments from '../../../pgadmin/tools/debugger/static/js/debugger_ui';

describe('debugger arguments dialog on a provider-tree function', () => {
  const providerItem = {
    _type: 'cde_resource', cde_resource_kind: 'function', label: 'f',
    cde_legacy_route: {gid: 1, sid: 18, did: 16384, scid: 16385, tid: null, oid: 76335, node_type: 'function'},
  };
  let shown;
  beforeEach(() => {
    shown = null;
    pgAdmin.Browser = {
      stdW: {md: 1}, stdH: {md: 1},
      tree: {
        selected: () => 'item',
        itemData: () => providerItem,
        getTreeNodeHierarchy: () => ({function: {_id: 76335}}),
      },
      notifier: {showModal: (_title, render) => { shown = render(() => {}); }},
    };
  });

  it('hands the dialog the inherited function node, not the provider item', () => {
    new FunctionArguments().show({}, 0, false, 5);
    expect(shown.props.pgData).toMatchObject({_type: 'function', _id: 76335});
    expect(shown.props.pgData._type).not.toBe('cde_resource');
  });
});
