/* Configure-only plan verification. No question text or credentials are cached here. */
(function(root,factory){
  const api=factory();
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.ICPreparation=api;
})(typeof globalThis!=="undefined"?globalThis:this,function(){
  "use strict";
  async function waitForReady(initial,expectedCount,read,{now=Date.now,sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms)),timeoutMs=65000,onPending=()=>{}}={}){
    const url=initial?.url;
    if(typeof url!=="string"||!/^\/guest\/studio\/[a-f0-9]{32}$/.test(url)||![3,6,14].includes(expectedCount))
      throw Error("The interview plan is incomplete. Retry to confirm your saved session.");
    const path="/api/v1/guest-interviews/"+url.split("/").pop()+"/preparation", deadline=now()+timeoutMs;
    let result=initial;
    while(true){
      const receipt=result?.preparation;
      if(result?.url!==url||!receipt||receipt.question_count!==expectedCount||!["pending","ready"].includes(receipt.status))
        throw Error("The interview plan does not match your saved session. Retry preparation.");
      if(receipt.status==="ready")return result;
      onPending();
      const remaining=deadline-now();
      if(remaining<=0)throw Error("Your setup is saved. Preparation is taking longer than expected. Retry without changing your selection.");
      await sleep(Math.min(800,remaining));
      if(now()>=deadline)throw Error("Your setup is saved. Preparation is taking longer than expected. Retry without changing your selection.");
      result=await read(path);
    }
  }
  return {waitForReady};
});
