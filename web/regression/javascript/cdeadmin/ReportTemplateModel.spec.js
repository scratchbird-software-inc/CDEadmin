/*
 * The designer's helpers over a report template (docs/REPORTING.md RP-TPL-01): the block tree, the fields a person may pick, the status buttons.
 * The host validates every template (tools/tests/test_report_templates.py); these check that the designer builds and tidies the tree correctly.
 */
import {addBlock, blockAt, duplicateBlock, fieldChoices, moveBlock, newBlock, newSample, parseSource, removeBlock, renameSample, samplesInUse, importsInUse, segmentsText,
  sourceColumns, sourceOptions, sourceValue, statusActions, typesInside, updateBlock, sameTemplate} from 'sources/cdeadmin_ui/modules/reporting/templateModel';

const template = (blocks = []) => ({name: 'T', parameters: [{key: 'period', label: 'Period', type: 'text', required: false, default: null}],
  samples: {hosts: {columns: ['host', 'team'], rows: [['a', 'x']]}}, blocks});
const B = (id, extra = {}) => ({id, type: 'text', content: [{text: id}], sensitive: false, ...extra});

describe('the block tree', () => {
  it('adds at the end, inside a holder, and finds a block by its path', () => {
    const holder = {id: 'h', type: 'conditional', blocks: [B('c1')], sensitive: false};
    let blocks = [B('a'), holder];
    blocks = addBlock(blocks, null, B('z'));
    blocks = addBlock(blocks, [1], B('c2'));
    expect(blocks.map((b) => b.id)).toEqual(['a', 'h', 'z']);
    expect(blocks[1].blocks.map((b) => b.id)).toEqual(['c1', 'c2']);
    expect(blockAt(blocks, [1, 1]).id).toBe('c2');
  });

  it('moves, removes and updates blocks at any depth without changing the original, and ignores a move past an end', () => {
    const blocks = [B('a'), {id: 'h', type: 'repeat', blocks: [B('c1'), B('c2')], sensitive: false}];
    const moved = moveBlock(blocks, [1, 1], -1);
    expect(moved[1].blocks.map((b) => b.id)).toEqual(['c2', 'c1']);
    expect(blocks[1].blocks.map((b) => b.id)).toEqual(['c1', 'c2']);
    expect(moveBlock(blocks, [0], -1)).toBe(blocks);                                     // already first: nothing moves
    expect(moveBlock(blocks, [1], 1)).toBe(blocks);                                      // already last
    expect(removeBlock(blocks, [1, 0])[1].blocks.map((b) => b.id)).toEqual(['c2']);
    expect(updateBlock(blocks, [1, 1], {sensitive: true})[1].blocks[1].sensitive).toBe(true);
    expect(blocks[1].blocks[1].sensitive).toBe(false);
  });

  it('duplicates a block with new ids all the way down', () => {
    const blocks = [{id: 'h', type: 'conditional', blocks: [B('c1')], sensitive: false}];
    const copy = duplicateBlock(blocks, [0]);
    expect(copy).toHaveLength(2);
    expect(copy[1].id).not.toBe('h');
    expect(copy[1].blocks[0].id).not.toBe('c1');
    expect(copy[1].blocks[0].content).toEqual([{text: 'c1'}]);
  });

  it('says what may go inside a conditional or a repeat: two levels, and never a repeat in a repeat', () => {
    const all = typesInside([0], {type: 'conditional'}, false);
    expect(all).toEqual(expect.arrayContaining(['repeat', 'conditional', 'table', 'text']));
    expect(typesInside([0], {type: 'repeat'}, false)).not.toContain('repeat');
    expect(typesInside([0], {type: 'repeat'}, false)).toContain('conditional');
    expect(typesInside([0, 1], {type: 'conditional'}, false)).not.toContain('conditional');
    expect(typesInside([0, 1], {type: 'conditional'}, false)).not.toContain('repeat');
    expect(typesInside([0], {type: 'conditional'}, true)).not.toContain('repeat');
  });

  it('builds a new block of every kind the host knows, each with its own id', () => {
    const kinds = ['heading', 'text', 'table', 'chart', 'image', 'page_break', 'toc', 'sign_off', 'prompt', 'conditional', 'repeat'];
    const ids = new Set(kinds.map((k) => newBlock(k, {samples: {hosts: {}}}).id));
    expect(ids.size).toBe(kinds.length);
    expect(newBlock('table', {samples: {hosts: {}}}).source).toEqual({kind: 'sample', name: 'hosts'});
    expect(newBlock('chart').alt).toBe('');
    expect(() => newBlock('script')).toThrow('Unknown block type');
    expect(newSample().rows).toHaveLength(2);
  });
});

describe('fields, sources and samples', () => {
  it('offers parameters and report facts, the current group only inside a repeat, and page numbers only in a footer', () => {
    const plain = fieldChoices(template()).map((c) => c.value);
    expect(plain).toEqual(expect.arrayContaining(['param:period', 'meta:title', 'meta:generated_at', 'meta:classification']));
    expect(plain).not.toContain('group:value');
    expect(plain).not.toContain('page');
    expect(fieldChoices(template(), {inRepeat: true}).map((c) => c.value)).toContain('group:value');
    expect(fieldChoices(template(), {footer: true}).map((c) => c.value)).toEqual(expect.arrayContaining(['page', 'pages']));
    expect(segmentsText(template(), [{text: 'For '}, {field: 'param:period'}])).toBe('For {Parameter: Period}');
  });

  it('lists sample data sets and asset types as sources and their columns', () => {
    const catalog = {asset_types: [{name: 'Server', fields: ['Owner', 'Expires']}]};
    expect(sourceOptions(template(), catalog).slice(0, 2)).toEqual([{value: 'sample:hosts', label: 'Sample data: hosts'}, {value: 'assets:Server', label: 'Assets: Server'}]);
    expect(sourceOptions(template(), catalog).map((o) => o.value)).toEqual(expect.arrayContaining(['sample:hosts', 'assets:Server', 'journal:7:', 'health:availability:7', 'health:alerts:90', 'health:trends:7', 'health:trends:90', 'incidents:list:30',
      'incidents:causes:90', 'incidents:timeline:period', 'backup:latest:90', 'backup:records:365', 'connections']));
    const withImport = {...template(), imports: {owners: {columns: ['Server', 'Owner'], rows: [['a', 'b']], file: 'e.xlsx'}}};
    expect(sourceOptions(withImport, catalog).find((o) => o.value === 'imported:owners').label).toBe('Imported spreadsheet: owners (e.xlsx)');
    ['incidents:timeline:period', 'incidents:causes:90', 'incidents:list:30', 'backup:latest:90', 'backup:records:30', 'health:trends:30', 'imported:owners'].forEach((v) => expect(sourceValue(parseSource(v))).toBe(v));
    expect(sourceColumns({kind: 'imported', name: 'owners'}, withImport, catalog)).toEqual(['Server', 'Owner']);
    expect(sourceColumns({kind: 'incidents', report: 'causes', days: 30}, template(), catalog)[0]).toBe('Cause');
    expect(sourceColumns({kind: 'backup', report: 'latest', days: 90}, template(), catalog)).toContain('Proof');
    expect([...importsInUse({blocks: [{id: 'a', type: 'table', source: {kind: 'imported', name: 'owners'}}, {id: 'c', type: 'conditional', condition: {kind: 'rows_exist', source: {kind: 'imported', name: 'x'}}, blocks: []}]})]).toEqual(['owners', 'x']);
    ['journal:30:operation', 'health:alerts:30', 'health:availability:7', 'connections', 'principals:3', 'display:j1:Uptime by host'].forEach((v) => expect(sourceValue(parseSource(v))).toBe(v));
    expect(sourceColumns({kind: 'connections'}, template(), catalog)).toEqual(['Connection', 'Engine', 'State']);
    expect(sourceColumns({kind: 'health', report: 'alerts', days: 7}, template(), catalog)).toEqual(['When (UTC)', 'Object', 'Event', 'State', 'Detail']);
    expect(parseSource('assets:Server')).toEqual({kind: 'assets', asset_type: 'Server'});
    expect(parseSource('sample:hosts')).toEqual({kind: 'sample', name: 'hosts'});
    expect(sourceValue({kind: 'assets', asset_type: 'Server'})).toBe('assets:Server');
    expect(sourceColumns({kind: 'sample', name: 'hosts'}, template(), catalog)).toEqual(['host', 'team']);
    expect(sourceColumns({kind: 'assets', asset_type: 'Server'}, template(), catalog)).toEqual(['Name', 'Status', 'Owner', 'Expires']);
    expect(sourceColumns({kind: 'assets', asset_type: 'Nope'}, template(), catalog)).toEqual([]);
  });

  it('renames a sample data set everywhere it is used and knows which are in use', () => {
    const src = {kind: 'sample', name: 'hosts'};
    const t = template([{id: 'a', type: 'table', source: src}, {id: 'h', type: 'conditional', condition: {kind: 'rows_exist', source: src}, blocks: [{id: 'r', type: 'repeat', source: src, blocks: []}]}]);
    expect([...samplesInUse(t)]).toEqual(['hosts']);
    const renamed = renameSample(t, 'hosts', 'estate');
    expect(Object.keys(renamed.samples)).toEqual(['estate']);
    expect(renamed.blocks[0].source.name).toBe('estate');
    expect(renamed.blocks[1].condition.source.name).toBe('estate');
    expect(renamed.blocks[1].blocks[0].source.name).toBe('estate');
    expect(renameSample(t, 'hosts', 'hosts')).toBe(t);
    expect(sameTemplate(t, JSON.parse(JSON.stringify(t)))).toBe(true);
  });
});

describe('status buttons', () => {
  it('shows only the steps a person may take, and approval only to an approver', () => {
    const labels = (status, can) => statusActions(status, can).map((a) => a.label);
    expect(labels('WIP', {canEdit: true, canApprove: false})).toEqual(['Mark as draft']);
    expect(labels('DRAFT', {canEdit: true, canApprove: false})).toEqual(['Send for approval', 'Back to work in progress']);
    expect(labels('PENDING', {canEdit: true, canApprove: false})).toEqual(['Send back']);
    expect(labels('PENDING', {canEdit: true, canApprove: true})).toEqual(['Approve', 'Send back']);
    expect(labels('PENDING', {canEdit: false, canApprove: true})).toEqual(['Approve']);
    expect(labels('APPROVED', {canEdit: true, canApprove: true})).toEqual(['Start a new version']);
    expect(labels('WIP', {canEdit: false, canApprove: false})).toEqual([]);
  });
});
