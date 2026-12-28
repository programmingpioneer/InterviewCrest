/* Same-origin audio and viseme playback. No browser microphone is used. */
(() => {
 "use strict";
 const studioIds=new Set(["studio:alex","studio:maya"]);
 const isStudio=id=>studioIds.has(id);
 async function catalog(){
  try{const r=await fetch("/api/v1/studio-voices",{cache:"no-store",credentials:"same-origin"});
   if(!r.ok)return [];const d=await r.json();
   return (d.voices||[]).filter(v=>isStudio(v.id)&&["Male","Female"].includes(v.gender)&&["alex","maya"].includes(v.avatar));
  }catch{return []}
 }
 async function request(path,payload,signal){
  const r=await fetch(path,{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload),signal});
  if(!r.ok)throw Error("Studio voice unavailable");
  const data=await r.json();
  if(data.voice!==payload.voice||typeof data.audio!=="string"||data.audio.length>3800000||!Array.isArray(data.cues)||!Number.isFinite(data.duration_ms))throw Error("Invalid voice data");
  const bytes=Uint8Array.from(atob(data.audio),c=>c.charCodeAt(0));
  return {blob:new Blob([bytes],{type:"audio/wav"}),cues:data.cues,duration:data.duration_ms};
 }
 function playback(data,{start=()=>{},end=()=>{},error=()=>{}}={}){
  const src=URL.createObjectURL(data.blob),audio=new Audio(src);
  audio.preload="auto";audio.playsInline=true;
  let closed=false,started=false;
  function clean(){
   if(closed)return;closed=true;
   audio.onplaying=audio.onended=audio.onerror=null;
   try{audio.pause();audio.removeAttribute("src");audio.load();}catch{}
   URL.revokeObjectURL(src);window.ICAvatar?.stop(audio);
  }
  function fail(){if(closed)return;clean();error()}
  audio.onplaying=()=>{if(closed||started)return;started=true;window.ICAvatar?.play(audio,data.cues);start()};
  audio.onended=()=>{if(closed)return;clean();end()};
  audio.onerror=fail;
  return {audio,stop:clean,begin(){try{const p=audio.play();p?.catch(fail)}catch{fail()}}};
 }
 window.ICStudioVoice={catalog,isStudio,request,playback};
})();
