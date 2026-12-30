/* Optional, cancellable one-slot warmup; no audio or user data retained. */
(function(root,factory){
  const api=factory();
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.ICVoiceWarmup=api;
})(typeof globalThis!=="undefined"?globalThis:this,function(){
  "use strict";
  function createWarmup(request){
    let highWater=-1,pending=null;
    function warm(index,voice){
      if(!Number.isInteger(index)||index<1||index<=highWater||pending)return false;
      const controller=new AbortController();
      highWater=index;pending=controller;
      Promise.resolve().then(()=>{
        if(!controller.signal.aborted)return request(index,voice,controller.signal);
      }).catch(()=>{}).finally(()=>{if(pending===controller)pending=null;});
      return true;
    }
    function cancel(){pending?.abort();pending=null;}
    return {warm,cancel};
  }
  return {createWarmup};
});
