/* Explicit, one-shot, local environmental sound check. */
importScripts("/v2-static/ambient-audio/noise-policy.js?v=1");
const root="/v2-static/mediapipe-audio-0.10.32/";
let classifier=null,loading=false,used=false;
onmessage=async({data:d})=>{
 if(d?.kind==="init"&&!loading&&!used){
  loading=true;
  try{
   const sdk=await import(root+"audio_bundle.mjs");
   const simd=WebAssembly.validate(new Uint8Array([0,97,115,109,1,0,0,0,1,5,1,96,0,1,123,3,2,1,0,10,10,1,8,0,65,0,253,15,253,98,11]));
   const stem=root+"wasm/audio_wasm_"+(simd?"internal":"nosimd_internal");
   classifier=await sdk.AudioClassifier.createFromOptions({wasmLoaderPath:stem+".js",wasmBinaryPath:stem+".wasm"},{baseOptions:{modelAssetPath:root+"yamnet.tflite",delegate:"CPU"},maxResults:8});
   postMessage({kind:"ready"});
  }catch{postMessage({kind:"failed"})}
 }else if(d?.kind==="check"&&classifier&&!used){
  used=true;const samples=d.samples,rate=d.rate;
  try{
   if(!(samples instanceof Float32Array)||!Number.isInteger(rate)||rate<8000||rate>96000||samples.length<rate||samples.length>rate*2)throw Error("invalid sample");
   let total=0;for(const s of samples){if(!Number.isFinite(s)||Math.abs(s)>1.01)throw Error("invalid sample");total+=s*s}
   let categories=[];
   for(const result of classifier.classify(samples,rate))for(const head of result.classifications||[])categories.push(...(head.categories||[]));
   const state=ICNoisePolicy.noiseDecision(categories,Math.sqrt(total/samples.length));
   postMessage({kind:"result",state});
  }catch{postMessage({kind:"failed"})}
  finally{samples?.fill?.(0);try{classifier.close()}catch{}classifier=null}
 }
};
