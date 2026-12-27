import {render} from '@testing-library/react';
import {Icon} from 'sources/cdeadmin_ui/icons';
import {resolveIconDefinition} from 'sources/cdeadmin_ui/icons/registry';
import {OPERATION_QUALIFIER_CLASSES, OPERATION_SUBJECT_CLASSES, OPERATION_VERB_CLASSES} from 'sources/cdeadmin_ui/icons/operationIcons';

describe('composed operation icons', () => {
  it('draws an operation as its object with the verb as a badge', () => {
    const def = resolveIconDefinition('operation.backup.database');
    expect(def).toEqual(expect.objectContaining({
      key: 'operation.backup.database', kind: 'component', license: 'PostgreSQL', category: 'action'}));
    expect(def.composed).toEqual(expect.objectContaining({verb: 'backup', kind: 'database'}));
    expect(def.composed.baseKey).toBe('object.database');
  });

  it('gives different icons to the same verb on different objects, and to different verbs on one object', () => {
    expect(resolveIconDefinition('operation.restore.database').composed.baseKey)
      .not.toBe(resolveIconDefinition('operation.restore.table').composed.baseKey);
    expect(resolveIconDefinition('operation.restore.table').composed.verb)
      .not.toBe(resolveIconDefinition('operation.backup.table').composed.verb);
  });

  it('renders the base and one badge', () => {
    const {container} = render(<Icon iconKey="operation.grant.role" label="Grant" />);
    const root = container.querySelector('[data-icon-key="operation.grant.role"]');
    expect(root).not.toBeNull();
    expect(root.querySelectorAll('svg[data-verb="grant"]')).toHaveLength(1);
    expect(root.children).toHaveLength(2);
  });

  it('falls back to the other badge for a verb with no drawing', () => {
    expect(resolveIconDefinition('operation.nonsense.table').composed.verb).toBe('other');
  });

  it('has a badge for every verb class', () => {
    expect(OPERATION_VERB_CLASSES).toHaveLength(34);
    OPERATION_VERB_CLASSES.forEach((verb) => {
      expect(resolveIconDefinition(`operation.${verb}.table`).composed.verb).toBe(verb);
    });
  });

  it('draws a subject glyph in place of the object icon, with the verb badge', () => {
    const def = resolveIconDefinition('operation.set.database.memory');
    expect(def.composed).toEqual(expect.objectContaining({verb: 'set', kind: 'database', subject: 'memory', baseKey: ''}));
    const {container} = render(<Icon iconKey="operation.set.database.memory" label="Set cache" />);
    const root = container.querySelector('[data-icon-key="operation.set.database.memory"]');
    expect(root.querySelectorAll('svg[data-subject="memory"]')).toHaveLength(1);
    expect(root.querySelectorAll('svg[data-verb="set"]')).toHaveLength(1);
  });

  it('has a glyph for every subject class and ignores an unknown one', () => {
    expect(OPERATION_SUBJECT_CLASSES).toHaveLength(49);
    OPERATION_SUBJECT_CLASSES.forEach((subject) => {
      expect(resolveIconDefinition(`operation.start.table.${subject}`).composed.subject).toBe(subject);
    });
    expect(resolveIconDefinition('operation.start.table.nonsense').composed.subject).toBe('');
  });

  it('adds a qualifier glyph at the upper right, with or without a subject', () => {
    expect(resolveIconDefinition('operation.edit.database.apply.q_catalog').composed)
      .toEqual(expect.objectContaining({subject: 'apply', qualifier: 'catalog'}));
    expect(resolveIconDefinition('operation.clean.table.q_flush').composed)
      .toEqual(expect.objectContaining({subject: '', qualifier: 'flush'}));
    const {container} = render(<Icon iconKey="operation.edit.database.apply.q_catalog" label="Apply catalog" />);
    const root = container.querySelector('[data-icon-key="operation.edit.database.apply.q_catalog"]');
    expect(root.querySelectorAll('svg[data-subject="apply"]')).toHaveLength(1);
    expect(root.querySelectorAll('svg[data-verb="edit"]')).toHaveLength(1);
    expect(root.querySelectorAll('svg[data-qualifier="catalog"]')).toHaveLength(1);
  });

  it('has a glyph for every qualifier class and ignores an unknown one', () => {
    expect(OPERATION_QUALIFIER_CLASSES).toHaveLength(43);
    OPERATION_QUALIFIER_CLASSES.forEach((q) => {
      expect(resolveIconDefinition(`operation.start.table.q_${q}`).composed.qualifier).toBe(q);
    });
    expect(resolveIconDefinition('operation.start.table.q_nonsense').composed.qualifier).toBe('');
  });
});

