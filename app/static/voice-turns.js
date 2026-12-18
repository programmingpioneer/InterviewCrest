/* One local audio operation at a time. No media/network access here. */
(function(root){
  "use strict";
  function createVoiceTurns(onChange=()=>{}){
    let active=null, serial=0, suspended=false;
    function notify(){onChange(active?.kind||"idle",suspended);}
    return Object.freeze({
      acquire(kind){
        if(suspended||active||!["microphone","playback","dictation"].includes(kind))return null;
        active=Object.freeze({kind,id:++serial});
        notify();return active;
      },
      owns(lease){return !!lease&&active===lease&&!suspended;},
      release(lease){
        if(!lease||active!==lease)return false;
        active=null;notify();return true;
      },
      suspend(){suspended=true;active=null;notify();},
      resume(){if(suspended){suspended=false;notify();}},
      state(){return active?.kind||"idle";}
    });
  }
  if(typeof module!=="undefined"&&module.exports){module.exports=createVoiceTurns;return;}
  const stage=document.querySelector(".call-stage");
  if(!stage)return;
  root.icVoiceTurns=createVoiceTurns((kind,suspended)=>{
    stage.dataset.audioOperation=kind;
    stage.dataset.audioSuspended=String(suspended);
  });
  let callPaused=false;
  function sync(){
    if(document.hidden||callPaused){
      if(stage.dataset.audioSuspended!=="true"){
        root.icVoiceTurns.suspend();
        root.dispatchEvent(new Event("ic:voice-suspend"));
      }
    }else root.icVoiceTurns.resume();
  }
  root.icSetCallPaused=value=>{callPaused=value===true;sync();};
  document.addEventListener("visibilitychange",sync);
  root.addEventListener("pagehide",()=>{
    root.icVoiceTurns.suspend();
    root.dispatchEvent(new Event("ic:voice-suspend"));
  });
  root.addEventListener("pageshow",sync);
})(typeof window!=="undefined"?window:globalThis);
