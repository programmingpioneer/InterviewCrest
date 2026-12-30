/* Bounded contiguous mono sample from the already-active local mic test. */
class ICNoiseSample extends AudioWorkletProcessor{
 constructor(){super();this.samples=new Float32Array(Math.round(sampleRate*1.6));this.offset=0;this.done=false;}
 process(inputs){
  if(this.done)return false;
  const channel=inputs[0]?.[0];if(!channel?.length)return true;
  const n=Math.min(channel.length,this.samples.length-this.offset);
  this.samples.set(channel.subarray(0,n),this.offset);this.offset+=n;
  if(this.offset===this.samples.length){this.done=true;this.port.postMessage({samples:this.samples,rate:sampleRate},[this.samples.buffer]);return false;}
  return true;
 }
}
registerProcessor("ic-noise-sample",ICNoiseSample);
