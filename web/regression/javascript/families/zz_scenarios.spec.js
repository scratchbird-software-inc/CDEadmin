/* Scratch: UI-built create and alter drafts for the scenarios in temp-workarea (not part of the suite). */
import fs from 'fs';
import {initialDraft, toBackendDraft, kindForm} from '../../../pgadmin/static/js/cdeadmin_ui/objects/descriptors';
import {recordFromResource} from '../../../pgadmin/static/js/cdeadmin_ui/objects';
import {loadEngineBundle} from './familyFixtures';

const DIR = '/home/dcalford/SandBox/temp-workarea/engine-review';
const SUF = process.env.SCEN || '';
const scenarios = JSON.parse(fs.readFileSync(`${DIR}/scenarios${SUF ? '_' + SUF : ''}.json`, 'utf8'));
const file = (name) => `${DIR}/${name}${SUF ? '_' + SUF : ''}.json`;
it('creates', () => {
  const out = [];
  for(const s of scenarios) {
    const bundle = loadEngineBundle(s.engine);
    const {form, variant} = kindForm(bundle, s.kind);
    const draft = {...initialDraft(form, {mode: 'create'}), ...s.create};
    if(variant) draft.variant = variant;
    out.push({...s, backend: toBackendDraft(form, draft, {mode: 'create'})});
  }
  fs.writeFileSync(file('scenario_creates'), JSON.stringify(out));
});
it('alters', () => {
  if(!fs.existsSync(file('scenario_resources'))) return;
  const resources = JSON.parse(fs.readFileSync(file('scenario_resources'), 'utf8'));
  const out = [];
  for(const s of scenarios) {
    const resource = resources[`${s.engine}:${s.kind}`];
    if(!resource) continue;
    const bundle = loadEngineBundle(s.engine);
    const {form, variant} = kindForm(bundle, s.kind);
    const record = {...recordFromResource(resource, {form, resources: []}), ...(variant ? {variant} : {})};
    const baseline = initialDraft(form, {mode: 'alter', record});
    const draft = {...baseline, ...s.alter};
    out.push({engine: s.engine, kind: s.kind, backend: toBackendDraft(form, draft, {mode: 'alter', baseline})});
  }
  fs.writeFileSync(file('scenario_alters'), JSON.stringify(out));
});
