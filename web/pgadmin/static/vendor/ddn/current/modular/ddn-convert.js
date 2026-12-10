/* DDN converters (Mermaid and more), an optional pack. Loaded the first time one is used. */
(function converterLoader(file) {
 const script=document.currentScript;
 if(!script?.src)throw Error('DDN converter pack needs a local script URL.');
 const base=new URL('.',script.src);let loaded,pending;
 Object.defineProperty(globalThis,'DDN_REGISTER_CONVERTER',{configurable:true,value:converters=>{loaded=Object.freeze({...converters});}});
 Object.defineProperty(globalThis,'DDN_LOAD_CONVERTER',{configurable:true,value:()=>{
  if(loaded)return Promise.resolve(loaded);
  if(pending)return pending;
  pending=new Promise(resolve=>{
   const element=document.createElement('script');element.async=true;
   if(script.nonce)element.nonce=script.nonce;
   let settled=false;
   const finish=()=>{if(settled)return;settled=true;clearTimeout(timer);element.onload=element.onerror=null;if(!loaded)element.remove();resolve(loaded);};
   const timer=setTimeout(finish,15000);
   element.onload=finish;element.onerror=finish;
   element.src=new URL(file,base).href;document.head.append(element);
  }).finally(()=>{pending=undefined;});
  return pending;
 }});
})("convert/pack.js");
