const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const path=require('node:path').join(__dirname,'../app/static/local-speech.js');
const source=fs.readFileSync(path,'utf8');
function fixture(initial,installResult=true,after='available'){
 let state=initial,installs=0,checks=0;
 class R {
  static async available(options){assert.equal(options.processLocally,true);assert.equal(options.langs[0],'en-US');checks++;return state;}
  static async install(options){assert.equal(options.processLocally,true);installs++;state=after;return installResult;}
 }
 R.prototype.processLocally=true;
 const w={SpeechRecognition:R}; vm.runInNewContext(source,{window:w,setTimeout,clearTimeout,Promise});
 return {api:w.ICLocalSpeech,installs:()=>installs,checks:()=>checks};
}
(async()=>{
 const ready=fixture('available');assert.equal(await ready.api.ensure(),'available');assert.equal(ready.installs(),0);
 const missing=fixture('downloadable');assert.equal(await missing.api.status(),'downloadable');assert.equal(await missing.api.ensure(),'available');assert.equal(missing.installs(),1);
 const busy=fixture('downloading');assert.equal(await busy.api.ensure(),'available');assert.equal(busy.installs(),1);
 const failed=fixture('downloadable',false,'downloadable');assert.equal(await failed.api.ensure(),'downloadable');assert.equal(failed.installs(),1);
 const unavailable=fixture('unavailable');assert.equal(await unavailable.api.ensure(),'unavailable');assert.equal(unavailable.installs(),0);
 const concurrent=fixture('downloadable');assert.deepEqual(await Promise.all([concurrent.api.ensure(),concurrent.api.ensure()]),['available','available']);assert.equal(concurrent.installs(),1);
 const w={};vm.runInNewContext(source,{window:w,setTimeout,clearTimeout,Promise});assert.equal(await w.ICLocalSpeech.ensure(),'unsupported');
 console.log('Local speech pack readiness fixtures PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
