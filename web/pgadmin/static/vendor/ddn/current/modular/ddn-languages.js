/* DDN optional interface languages. Each language loads only when chosen. */
(function languageLoader(catalogue) {
 const script=document.currentScript;
 if(!script?.src)throw Error('DDN language pack needs a local script URL.');
 const base=new URL('.',script.src),known=new Map(catalogue.map(language=>[language.locale,language])),loaded=new Map(),pending=new Map();
 Object.defineProperty(globalThis,'DDN_LANGUAGES',{configurable:true,value:Object.freeze(catalogue.map(language=>Object.freeze({locale:language.locale,name:language.name,...(language.direction?{direction:language.direction}:{}),...(language.draft?{draft:true}:{})})))});
 Object.defineProperty(globalThis,'DDN_REGISTER_LANGUAGE',{configurable:true,value:(locale,messages)=>{
  if(!known.has(locale))throw Error('Unknown DDN language resource.');
  loaded.set(locale,Object.freeze({...messages}));
 }});
 Object.defineProperty(globalThis,'DDN_LOAD_LANGUAGE',{configurable:true,value:async locale=>{
  const language=known.get(locale);
  if(!language)return undefined;
  if(loaded.has(locale))return loaded.get(locale);
  if(pending.has(locale))return pending.get(locale);
  if(language.fontFile&&!document.querySelector('script[data-ddn-font="'+locale+'"]')){const f=document.createElement('script');f.async=true;f.dataset.ddnFont=locale;if(script.nonce)f.nonce=script.nonce;f.src=new URL(language.fontFile,base).href;document.head.append(f);}
  const task=new Promise(resolve=>{
   const element=document.createElement('script');element.async=true;
   if(script.nonce)element.nonce=script.nonce;
   let settled=false;
   const finish=()=>{if(settled)return;settled=true;clearTimeout(timer);element.onload=element.onerror=null;if(!loaded.has(locale))element.remove();resolve(loaded.get(locale));};
   const timer=setTimeout(finish,15000);
   element.onload=finish;element.onerror=finish;
   element.src=new URL(language.file,base).href;document.head.append(element);
  }).finally(()=>pending.delete(locale));
  pending.set(locale,task);return task;
 }});
 globalThis.dispatchEvent(new Event('ddn-languages'));
})([{"locale":"cs","name":"Čeština","draft":true,"file":"languages/cs.js"},{"locale":"de","name":"Deutsch","draft":true,"file":"languages/de.js"},{"locale":"es","name":"Español","draft":true,"file":"languages/es.js"},{"locale":"fr","name":"Français","draft":true,"file":"languages/fr.js"},{"locale":"hi","name":"हिन्दी","draft":true,"file":"languages/hi.js","fontFile":"languages/hi-font.js"},{"locale":"id","name":"Bahasa Indonesia","draft":true,"file":"languages/id.js"},{"locale":"it","name":"Italiano","draft":true,"file":"languages/it.js"},{"locale":"ja","name":"日本語","draft":true,"file":"languages/ja.js"},{"locale":"ko","name":"한국어","draft":true,"file":"languages/ko.js"},{"locale":"pa","name":"ਪੰਜਾਬੀ","draft":true,"file":"languages/pa.js","fontFile":"languages/pa-font.js"},{"locale":"pl","name":"Polski","draft":true,"file":"languages/pl.js"},{"locale":"pt-BR","name":"Português (Brasil)","draft":true,"file":"languages/pt-BR.js"},{"locale":"ru","name":"Русский","draft":true,"file":"languages/ru.js"},{"locale":"sv","name":"Svenska","draft":true,"file":"languages/sv.js"},{"locale":"zh-Hans","name":"简体中文","draft":true,"file":"languages/zh-Hans.js"},{"locale":"zh-Hant","name":"繁體中文","draft":true,"file":"languages/zh-Hant.js"}]);
