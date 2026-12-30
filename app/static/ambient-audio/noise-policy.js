/* Return coarse environmental guidance only; no categories or confidence leave the worker. */
(function(root){
 "use strict";
 function noiseDecision(categories,rms){
  if(!Array.isArray(categories)||!Number.isFinite(rms))return "uncertain";
  const speech=new Set(["Speech","Conversation","Narration, monologue","Whispering","Speech synthesizer"]);
  const noise=new Set(["Noise","White noise","Pink noise","Background noise","Wind","Fan","Engine","Music","Air conditioning","Traffic noise, roadway noise"]);
  let s=0,n=0,quiet=0;
  for(const c of categories){if(!Number.isFinite(c?.score))continue;if(speech.has(c.categoryName))s=Math.max(s,c.score);else if(noise.has(c.categoryName))n=Math.max(n,c.score);else if(c.categoryName==="Silence")quiet=Math.max(quiet,c.score)}
  if(s>=.38)return "speech";
  if(n>=.48&&rms>=.012)return "noise";
  if(quiet>=.45&&rms<.016)return "quiet";
  return "uncertain";
 }
 const api={noiseDecision};if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.ICNoisePolicy=api;
})(typeof self!=="undefined"?self:globalThis);
