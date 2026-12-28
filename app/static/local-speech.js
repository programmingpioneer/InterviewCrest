/* Origin-scoped browser-local English recognition; never remote ASR. */
(() => {
 "use strict";
 const options=()=>({langs:["en-US"],processLocally:true});
 const get=()=>window.SpeechRecognition||window.webkitSpeechRecognition;
 let inFlight=null;
 function within(promise,ms){
  return new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error("timeout")),ms);
   Promise.resolve(promise).then(v=>{clearTimeout(timer);resolve(v)},e=>{clearTimeout(timer);reject(e)});
  });
 }
 async function status(){
  const R=get();
  if(!R||!("processLocally" in R.prototype)||typeof R.available!=="function")return "unsupported";
  try{
   const result=await within(R.available(options()),8000);
   return ["available","downloadable","downloading","unavailable"].includes(result)?result:"unavailable";
  }catch{return "unavailable";}
 }
 function ensure(progress=()=>{}){
  if(inFlight)return inFlight;
  inFlight=(async()=>{
   let state=await status();
   if(state==="available")return state;
   const R=get();
   if(!["downloadable","downloading"].includes(state)||typeof R?.install!=="function")return state;
   // A browser may mask an already-installed language pack for a new origin.
   // Invoke install only following an explicit test/Start user action.
   progress("Preparing on-device English speech recognition. Your timer has not started.");
   try{
    const ok=await within(R.install(options()),90000);
    if(!ok)return await status();
    state=await status();
    return state;
   }catch{return await status();}
  })().finally(()=>{inFlight=null});
  return inFlight;
 }
 window.ICLocalSpeech={status,ensure};
})();
