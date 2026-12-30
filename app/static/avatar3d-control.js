/* One selected, optional 3D model; late loading may never replace a newer identity. */
(function(root){
 "use strict";
 function createAvatarController(load,eligible,onState){
  let selected=null,request=null,active=null,generation=0,pending=null;
  function release(){
   generation++;request?.abort();request=null;active?.dispose();active=null;pending=null;
  }
  function select(id){
   if(id===selected)return pending||Promise.resolve(active);
   release();selected=id;
   if(!eligible(id)){onState("fallback",id);return Promise.resolve(null)}
   const owned=generation,controller=new AbortController();request=controller;onState("loading",id);
   pending=(async()=>{
    try{
     const model=await load(id,controller.signal);
     if(owned!==generation||controller.signal.aborted){model?.dispose();return null}
     if(!model){onState("fallback",id);return null}
     active=model;onState("ready",id);return model;
    }catch{if(owned===generation)onState("fallback",id);return null}
    finally{if(owned===generation){pending=null;request=null}}
   })();
   return pending;
  }
  return {select,dispose(){release();selected=null},prepareAudio(ctx){return active?.prepareAudio?.(ctx)},attachAudio(ctx,source){return active?.attachAudio(ctx,source)},stopAudio(){active?.stopAudio()},pose(w,h){active?.pose(w,h)}};
 }
 if(typeof module!=="undefined"&&module.exports)module.exports={createAvatarController};
 else root.ICAvatar3DControl={createAvatarController};
})(typeof self!=="undefined"?self:globalThis);
