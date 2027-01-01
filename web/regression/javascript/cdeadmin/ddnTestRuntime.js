// The notation project's own library, for comparison in tests only: Studio never loads it in the browser.
import {configure} from '@testing-library/react';
import * as api from '../../../pgadmin/static/vendor/ddn/current/complete/sbn-viewer.js';
import {createVerifier,verifySourcesWithModel} from '../../../pgadmin/static/vendor/ddn/current/complete/sbn-verifier.js';
import * as designer from '../../../pgadmin/static/vendor/ddn/current/complete/sbn-visual-designer.js';
import * as language from '../../../pgadmin/static/vendor/ddn/current/modules/language/src/index.js';
import * as model from '../../../pgadmin/static/vendor/ddn/current/modules/model/src/index.js';
import {validateDDNFiles} from 'sources/cdeadmin_ui/integrations/ddn/contracts';
import {upgradeFileName} from 'sources/cdeadmin_ui/integrations/ddn/format';

let sourceGeneration=0;
function sourceSet(files,entry) {
  const revision=`cde-source-${++sourceGeneration}`;
  return {entry:upgradeFileName(entry),files:Object.entries(validateDDNFiles(files)).map(([id,text])=>({id,text,revision,encoding:'utf-8',writable:false}))};
}
function checkOpen(result) {
  const errors=result.diagnostics.filter(item=>item.severity==='error');
  if(!result.snapshot || errors.length) throw new Error(errors.map(item=>item.message).join('\n') || 'The source was not admitted.');
  return result;
}
function entriesOf(snapshot) {
  const entries=new Map();
  for(const item of model.listRecords(snapshot.normalized).filter(row=>row.kind==='view')) {
    if(!entries.has(item.file)) entries.set(item.file,{file:item.file,views:[]});
    entries.get(item.file).views.push({id:item.ref.id,name:item.record.title || item.record.name});
  }
  return [...entries.values()];
}
async function captureSVG(viewer,{entry,view}) {
  const capture=await viewer.capture({scope:{kind:'view',target:{file:entry,id:view}},format:'svg',extent:'content',includePreview:false,partial:'label',stale:'label'});
  if(!capture.ok) throw new Error(capture.diagnostics.map(item=>item.message).join('\n') || capture.reason);
  const artifact=capture.artifacts.find(item=>item.mime==='image/svg+xml');
  return {svg:await artifact.blob.text(),manifest:capture.manifest,diagnostics:capture.manifest.warnings};
}
export const libraries={viewer:{...api,createVerifier,verifySourcesWithModel,createBrowserRuntimeOptions:api.createCompleteRuntimeOptions},language,model,
  loader:{loadEntry:async()=>designer}};
export function setupDDNDOM() {
  configure({asyncUtilTimeout:5000});
  window.innerHeight=1200;
  if(!SVGElement.prototype.getScreenCTM) SVGElement.prototype.getScreenCTM=function() {return {a:1,b:0,c:0,d:1,e:0,f:0,inverse(){return this;}};};
  jest.spyOn(HTMLCanvasElement.prototype,'getContext').mockImplementation(()=>({measureText:text=>({width:String(text).length*8})}));
  if(!Blob.prototype.arrayBuffer) Blob.prototype.arrayBuffer=function() {return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsArrayBuffer(this);});};
  if(!Blob.prototype.text) Blob.prototype.text=function() {return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsText(this);});};
}
export function metricRows(snapshot) {
  const parsed=language.decodeSources(sourceSet(snapshot.files || snapshot,snapshot.entry || 'dashboard.sbnd'));
  if(!parsed.syntaxValid) throw Error(JSON.stringify(parsed.diagnostics));
  return model.listRecords(parsed.normalized).find(item=>item.kind==='data' && item.ref.id==='observations')?.record.rows || [];
}
export async function createTestWorkspace(files) {
  const host=document.createElement('div');document.body.appendChild(host);
  const runtime=api.createRuntime(api.createCompleteRuntimeOptions()), viewer=api.createViewer(host,{runtime,controls:'host'});
  try {checkOpen(await viewer.open(sourceSet(files,Object.keys(files)[0])));} catch(error) {viewer.destroy();runtime.destroy();host.remove();throw error;}
  return {
    entries:()=>entriesOf(runtime.snapshot()),
    validate:async()=>runtime.verifier.verifyModel(runtime.snapshot(),{scope:{kind:'workarea'},purpose:'view',level:'semantic'}),
    render:async({entry,view})=> {
      await viewer.navigate({kind:'expand-view',target:{file:entry,id:view}});
      return captureSVG(viewer,{entry,view});
    },
    destroy:()=>{viewer.destroy();runtime.destroy();host.remove();},
  };
}
export default {createWorkspace:createTestWorkspace};
