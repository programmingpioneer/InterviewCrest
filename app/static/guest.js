(() => {
  "use strict";
  const get = id => document.getElementById(id);
  const setText=(node,text)=>{if(node&&node.textContent!==String(text))node.textContent=String(text)};
  const message = get("guest-message");

  async function api(path, data, timeoutMs=0) {
    const options = {cache: "no-store"};
    if (data !== undefined) {
      options.method = "POST";
      options.headers = {"Content-Type": "application/json"};
      options.body = JSON.stringify(data);
    }
    let response;
    const scope=path.endsWith("/claim")?"report":"interview";
    const controller=timeoutMs?new AbortController():null;
    if(controller)options.signal=controller.signal;
    const timer=controller?setTimeout(()=>controller.abort(),timeoutMs):null;
    let result;
    try{response=await fetch(path,options);result=await response.json().catch(()=>null);}
    catch{throw Object.assign(Error(window.ICErrors?.network(scope)||"Connection unavailable. Check your connection and retry."),{uncertain:true});}
    finally{clearTimeout(timer);}
    if(["beta_access_required","sign_in_required"].includes(result?.error)){window.ICCloudVoice?.betaRequired(result.error);throw Error(result.error==="sign_in_required"?"Sign in to use cloud AI, or turn off cloud AI feedback.":"Beta access required for cloud AI. Unlock access or turn off cloud AI feedback.");}
    if(result?.error==="guest_trial_used"){
      if(message&&!get("guest-trial-signin")){
        const link=document.createElement("a");
        link.id="guest-trial-signin";link.href="/login";link.textContent="Sign in";
        link.className="text-cobalt underline font-body text-body-sm";
        message.after(link);
      }
      throw Error("Your free interview is used. Sign in to start another interview.");
    }
    if(!response.ok)throw Object.assign(Error(window.ICErrors?.http(response.status,result?.detail,scope)||"Unable to complete the interview action. Refresh the current page before retrying."),{status:response.status,uncertain:response.status===408||response.status>=500});
    if(!result)throw Object.assign(Error("The service returned an incomplete response. Refresh to check whether your interview changed before retrying."),{uncertain:true});
    return result;
  }

  for (const group of document.querySelectorAll(".g-quick")) {
    const select = group.closest("form").elements.role;
    const picks = group.querySelectorAll("button");
    const sync = () => {
      for (const pick of picks) pick.setAttribute("aria-pressed", String(pick.dataset.rolePick === select.value));
    };
    group.addEventListener("click", event => {
      const pick = event.target.closest("[data-role-pick]");
      if (!pick) return;
      select.value = pick.dataset.rolePick;
      select.dispatchEvent(new Event("change", {bubbles: true}));
    });
    select.addEventListener("change", sync);
    sync();
  }

  const setup = get("guest-setup");
  if (setup) {
    const submit = document.querySelector('button[type="submit"][form="guest-setup"]') || setup.querySelector('button[type="submit"]');
    let attempt = crypto.randomUUID(), lastSetup = null, launchGeneration = 0;
    const buttonLabel=submit.querySelector("span:nth-child(2)");
    const label=text=>{if(buttonLabel)buttonLabel.textContent=text;};
    window.addEventListener("pagehide",()=>{launchGeneration++;});
    window.addEventListener("pageshow",event=>{if(event.persisted){setup.inert=false;setup.removeAttribute("aria-busy");submit.disabled=false;label("Enter Live Interview Room");const preparing=get("interview-preparation");if(preparing)preparing.hidden=true;}});
    setup.addEventListener("submit", async event => {
      event.preventDefault();
      if (submit.disabled) return;
      if(!window.ICSetupReadiness?.report()){return;}
      const voicePreference=window.icLiveVoicePreference?.();
      if(window.icLiveVoicePreference&&!voicePreference){message.textContent="Select an available English interviewer voice before starting.";(get("voice-picker")&&!get("voice-picker").hidden?get("voice-picker-trigger"):get("voice-select"))?.focus();return;}
      if(document.querySelector('[data-camera-required="true"]')&&!window.ICCamera?.ready()){
        message.textContent="Test your camera successfully before entering the interview.";
        get("camera-toggle")?.focus();get("camera-toggle")?.scrollIntoView({block:"center"});
        return;
      }
      if(window.ICMicCheck&&!window.ICMicCheck.ready()){
        message.textContent="Complete the microphone test before entering.";get("mic-toggle")?.focus();get("mic-toggle")?.scrollIntoView({block:"center"});return;
      }
      if(window.ICSetupDevices&&!window.ICSetupDevices.speakerReady()){
        message.textContent="Complete the speaker or voice preview before entering.";get("check-speaker")?.focus();get("check-speaker")?.scrollIntoView({block:"center"});return;
      }
      const generation=++launchGeneration;
      submit.disabled = true;
      setup.setAttribute("aria-busy", "true");
      if(window.ICLocalSpeech&&!window.ICCloudVoice?.setupReady()){
        const readiness=await window.ICLocalSpeech.ensure(text=>{message.textContent=text;});
        window.ICSetupSpeech?.refresh(readiness);
        if(readiness!=="available"){
          message.textContent="Voice captions are not ready. Check the Voice captions section.";
          submit.disabled=false;setup.removeAttribute("aria-busy");get("ic-speech-readiness")?.scrollIntoView({block:"center"});return;
        }
      }
      message.textContent = "Preparing your interview…";
      if(!window.ICSetupReadiness?.report()){submit.disabled=false;setup.removeAttribute("aria-busy");return;}
      const values = new FormData(setup);
      const preparing=get("interview-preparation");if(preparing)preparing.hidden=false;
      setup.inert=true;
      try {
        const payload = {
          fast_interview: true, role: Number(values.get("role")), level: values.get("level"),
          focus: values.get("focus"), focus_tracks: (values.get("focus_tracks")||"").split(",").filter(Boolean), article: values.get("article"), live: values.get("live") === "yes", cloud_consent: values.get("cloud_consent") === "yes", duration_seconds:Number(values.get("duration_seconds")||60),
          ...(values.get("custom_role")?{custom_role:values.get("custom_role"),interview_context:values.get("interview_context")||""}:{}),
        };
        const signature=JSON.stringify(payload);
        if(lastSetup!==null&&signature!==lastSetup)attempt=crypto.randomUUID();
        lastSetup=signature;
        label("Preparing interview...");
        const initial=await api("/api/v1/guest-interviews",{attempt,...payload},15000);
        const expectedCount=({60:3,300:6,900:14})[payload.duration_seconds];
        const result=await window.ICPreparation.waitForReady(initial,expectedCount,path=>api(path,undefined,8000),{
          onPending:()=>{if(generation===launchGeneration)message.textContent="Preparing your personalized question plan. Stay on this page.";},
        });
        if(generation!==launchGeneration)return;
        if(!window.ICSetupReadiness?.ready())throw Error("Your interview plan is ready. Complete the device checks again, then retry.");
        label("Interview ready");
        message.textContent=result.fallback?"Reference plan ready. Opening interview.":"Question plan ready. Opening interview.";
        if(window.ICCamera?.ready()){const id=result.url.split("/").pop();try{sessionStorage.setItem("ic:camera-session",id)}catch{}window.ICCameraLook?.persistForSession(id);window.ICCamera?.persistForSession?.(id); }
        if(voicePreference){try{sessionStorage.setItem("ic:guest-audio:"+result.url.split("/").pop(),JSON.stringify(voicePreference));}catch{}}
        location.assign(result.url);
      } catch (error) {
        if(generation!==launchGeneration)return;
        message.textContent = error.message;
        label("Retry preparation");
        if(preparing)preparing.hidden=true;
        setup.inert=false;
        window.ICNotify?.error("Interview preparation failed",error.message);
        submit.disabled = false;
        setup.removeAttribute("aria-busy");
      }
    });
    return;
  }

  const score = get("guest-score");
  if (score) {
    const endpoint = "/api/v1/guest-interviews/" + score.dataset.session;
    function wireClaim() {
      const claim = get("guest-claim");
      const checking = score.dataset.pending === "true";
      if (!claim || claim.dataset.icClaimReady==="true") return;
      claim.dataset.icClaimReady="true";claim.disabled = false;
      claim.addEventListener("click", async () => {
        claim.disabled = true;
        score.setAttribute("aria-busy","true");
        try {
          const result = await api(endpoint + "/claim", {});
          location.replace(result.url);
        } catch (error) {
          get("guest-message").textContent = error.message;
          claim.disabled = false;
          score.removeAttribute("aria-busy");
        }
      });
      if (score.dataset.open === "true") claim.click();
    }
    wireClaim();
    if (score.dataset.pending === "true") {
      let failures=0,started=Date.now(),refreshing=false;
      const pauseReview=(message)=>{
        score.dataset.reviewSync="failed";score.removeAttribute("aria-busy");
        const status=get("score-review-status")||get("guest-message");
        if(status)status.textContent=message;
        const retry=get("score-review-retry");if(retry)retry.hidden=false;
      };
      const refresh = async () => {
        if (!score.isConnected||refreshing) return;
        if(Date.now()-started>90000){pauseReview("Feedback is still syncing. Your saved score remains available. Retry when ready.");return;}
        refreshing=true;
        try {
          const state = await api(endpoint,undefined,8000);
          if (state.waiting && Number(score.dataset.reviewPending) === state.reviewing) {
            const status=get("score-review-status");
            if(status?.dataset.reviewSummary)setText(status,status.dataset.reviewSummary);
            failures=0;setTimeout(refresh,2500);return;
          }
          // Update only the report content; preserve the shared navigation and page.
          const response = await fetch(location.href,{cache:"no-store"});
          if (!response.ok) throw Error("Could not load the final feedback.");
          if (response.redirected) {location.replace(response.url);return;}
          const doc = new DOMParser().parseFromString(await response.text(),"text/html");
          const next = doc.getElementById("guest-score");
          if(!next) throw Error("Could not load saved feedback.");
          const originalSelected=get("tab-original")?.getAttribute("aria-pressed")==="true";
          const scroll=window.scrollY;
          next.querySelectorAll("script").forEach(el=>el.remove());
          if(!window.ICPatchFeedback?.(score,next))throw Error("Feedback refresh unavailable");
          score.removeAttribute("aria-busy");
          window.ICInitQuickScore?.();
          if(originalSelected)get("tab-original")?.click();
          window.scrollTo(0,scroll);
          wireClaim();
          failures=0;
          if(score.dataset.pending==="true")setTimeout(refresh,2500);
        } catch (error) {
          const status=get("score-review-status")||get("guest-message");
          if(++failures>=5){pauseReview("Could not refresh optional feedback. Your saved score remains available. Retry when ready.");return;}
          if(status)status.textContent="Checking review status again...";
          setTimeout(refresh,3000);
        } finally{refreshing=false;}
      };
      document.addEventListener("click",event=>{if(event.target.closest("#score-review-retry")){delete score.dataset.reviewSync;get("score-review-retry").hidden=true;get("score-review-status").textContent="Checking saved feedback...";failures=0;started=Date.now();refresh();}});
      setTimeout(refresh,900);
    }
    return;
  }

  const main = get("main");
  if (!main?.dataset.guest) return;
  const endpoint = "/api/v1/guest-interviews/" + main.dataset.guest;
  const answer = get("answer");
  const form = get("answer-form");
  const submit = form.querySelector('button[type="submit"]');
  const finish = get("guest-finish");
  const start = get("call-start");
  const captions = get("guest-captions");
  let question = null, planWaitStarted=null;
  const planRetry=get("ic-plan-retry");
  planRetry?.addEventListener("click",()=>{planWaitStarted=null;planRetry.hidden=true;refresh();});
  let dictation = null;
  let inFlight = false;
  let stopped = false, recovering=false, refreshRequest=null;
  const sessionRetry=get("ic-session-retry");
  const uncertain=error=>error.uncertain===true||error.status===409&&!/expired/i.test(error.message);
  function lockRecovery(){
    start.disabled=finish.disabled=submit.disabled=true;answer.readOnly=true;
    main.setAttribute("aria-busy","false");
    if(sessionRetry)sessionRetry.hidden=false;
  }
  function interrupt(text){
    if(stopped)return;
    const first=!recovering;
    recovering=true;main.dataset.recovering="true";
    if(first)window.dispatchEvent(new Event("ic:network-interrupt"));
    lockRecovery();message.textContent=text;
  }
  function recoverSoon(){if(recovering&&navigator.onLine&&!inFlight&&!clockRequest)refresh();}
  sessionRetry?.addEventListener("click",()=>refresh());
  window.addEventListener("offline",()=>interrupt("Connection lost. Saved answers stay safe. The interview timer continues; reconnect to check your session."));
  window.addEventListener("online",recoverSoon);
  const timed=main.dataset.timed==="true";
  let voiceCapture=null, callEnd=null, turnEnd=null, waitEnd=null, turnBudget=0, callBudget=0, timedOut=null, clockLoop=null, clockRequest=null;
  const fmt=ms=>{const sec=Math.max(0,Math.ceil(ms/1000));return [Math.floor(sec/60),sec%60].map(n=>String(n).padStart(2,"0")).join(":")};
  function checkClock(){
    if(!timed||stopped)return;
    const now=performance.now(),running=turnEnd!==null;
    const callLeft=running?Math.max(0,callEnd-now):callBudget;
    const turnLeft=running?Math.max(0,turnEnd-now):turnBudget;
    setText(get("timer"),fmt(callLeft));
    setText(get("turn-timer"),fmt(turnLeft));
    setText(get("turn-clock-label"),running?"Answer time remaining":"Waiting for you to speak");
    get("turn-progress").value=Math.max(0,Math.min(100,100*turnLeft/Math.max(1,turnBudget)));
    get("ic-turn-time").dataset.urgent=String(running&&turnLeft<=5000);
    const expired=running?turnLeft<=0:waitEnd!==null&&waitEnd<=now;
    if(expired&&!recovering&&!clockRequest&&!inFlight&&!document.hidden&&question!==null&&timedOut!==question&&(!main.dataset.cameraRequired||main.dataset.callState==="active"&&window.ICCamera?.ready())){
      timedOut=question;main.dataset.timedExpired="true";
      window.dispatchEvent(new Event("ic:turn-timeout"));
    }
  }
  function clockFrom(status){
    if(!timed)return;
    get("ic-turn-time").hidden=false;
    const now=performance.now();
    turnBudget=status.turn_budget_ms??(Number(status.duration_seconds||main.dataset.duration)*1000/Math.max(1,status.total||3));
    callBudget=status.call_remaining_ms??Number(main.dataset.duration)*1000;
    const running=status.turn_clock_running??(status.turn_remaining_ms!==null&&status.call_remaining_ms!==null);
    callEnd=running?now+status.call_remaining_ms:null;
    turnEnd=running?now+status.turn_remaining_ms:null;
    waitEnd=status.answer_wait_remaining_ms==null?null:now+status.answer_wait_remaining_ms;
    if(timedOut!==question)main.dataset.timedExpired="false";
    if(!clockLoop)clockLoop=setInterval(checkClock,200);
    checkClock();
  }
  async function startAnswerClock(){
    if(!timed||stopped||recovering||question===null||turnEnd!==null||main.dataset.callState!=="active")return;
    if(clockRequest)return clockRequest;
    const index=question;
    clockRequest=(async()=>{
      try{
        const state=await api(endpoint+"/turn-start",{index},10000);
        if(!stopped&&question===index&&state.answered===index)clockFrom(state);
      }catch(error){if(uncertain(error))interrupt("Could not confirm the answer timer. Reconnect to check your session.");else message.textContent=error.message;}
      finally{clockRequest=null;recoverSoon();}
    })();
    return clockRequest;
  }
  window.icStartHostedTurn=startAnswerClock;
  if(timed){
    window.icBeginTimedCall=async()=>{
      if(recovering)return false;
      const R=window.SpeechRecognition||window.webkitSpeechRecognition;
      try{
        if(window.icSelectedVoiceReady&&!window.icSelectedVoiceReady()){message.textContent="Selected voice unavailable. Return to Configure to choose an available voice.";return false;}
        const within=(promise,ms)=>new Promise((resolve,reject)=>{const timer=setTimeout(()=>reject(Error("Device check timed out. Retry when ready.")),ms);Promise.resolve(promise).then(v=>{clearTimeout(timer);resolve(v)},e=>{clearTimeout(timer);reject(e)})});
        const hosted=await window.ICCloudVoice?.beginChoice();
        if(hosted===false)return false;
        const readiness=hosted==="hosted"?"available":window.ICLocalSpeech?await window.ICLocalSpeech.ensure(text=>{get("call-status").textContent=text;}):
          R&&"processLocally" in R.prototype&&typeof R.available==="function"?await within(R.available({langs:["en-US"],processLocally:true}),8000):"unsupported";
        if(readiness!=="available"){
          message.textContent="On-device English speech recognition is not ready. Retry microphone to prepare speech support. Your timer has not started.";return false;
        }
        if(!navigator.mediaDevices?.getUserMedia){message.textContent="Microphone access is unavailable here. Use a supported browser with microphone access, then retry.";return false;}
        message.textContent="Checking microphone permission before starting the timer...";
        const request=navigator.mediaDevices.getUserMedia({audio:true,video:false});
        let stream;
        try{stream=await within(request,10000);if(!stream.getAudioTracks().some(t=>t.readyState==="live"))throw Error("No live microphone track.");}
        catch(error){request.then(s=>s.getTracks().forEach(t=>t.stop())).catch(()=>{});const reason=error?.message?.includes("timed out")?"TimeoutError":error?.name;message.textContent=(window.ICErrors?.media("microphone",reason)||"Microphone could not start. Check permissions and retry.")+" The timer has not started.";return false;}
        finally{stream?.getTracks().forEach(t=>t.stop());}
        message.textContent="";
        if(recovering)return false;
        const state=await api(endpoint+"/begin",{},10000);if(recovering)return false;update(state);return !state.finished;
      }catch(error){if(uncertain(error)){interrupt("Could not confirm the call. Reconnect to check your session.");recoverSoon();}else message.textContent=error.message;return false;}
    };
    window.addEventListener("ic:speech-start",()=>{startAnswerClock();});
    window.addEventListener("ic:voice-captured",event=>{voiceCapture=event.detail;startAnswerClock();});
    window.addEventListener("ic:skip-turn",async()=>{
      if(inFlight||stopped||recovering||question===null||(main.dataset.cameraRequired&& !window.ICCamera?.ready()))return;
      inFlight=true;main.dataset.saving="true";message.textContent="Time is up. No spoken answer captured.";
      try{const currentQuestion=get("question-text").textContent;const currentIndex=question;const state=await api(endpoint+"/skip",{index:question},10000);window.dispatchEvent(new CustomEvent("ic:turn-skipped",{detail:{index:currentIndex,question:currentQuestion}}));answer.value="";voiceCapture=null;dictation=null;captions.textContent="";captions.hidden=true;update(state,true);}
      catch(error){timedOut=null;if(uncertain(error))interrupt("Could not confirm the skipped turn. Checking your saved session.");else message.textContent=error.message;}
      finally{inFlight=false;main.dataset.saving="false";if(recovering)lockRecovery();window.dispatchEvent(new Event("ic:room-state"));recoverSoon();}
    });
  }

  function update(status,natural=false) {
    if(stopped)return;
    if(status.cancelled===true){
      stopped=true;clearInterval(clockLoop);answer.value="";answer.disabled=submit.disabled=true;
      main.dataset.sessionStatus="submitted";window.icSetCallPaused(true);
      window.ICCamera?.stop("Camera released.");location.replace(status.url||"/guest/setup");return;
    }
    if (status.finished) {
      const closing=natural&&main.dataset.callState==="active"&&!document.hidden;
      stopped = true;clearInterval(clockLoop);
      answer.value = "";answer.disabled=submit.disabled=true;
      main.dataset.sessionStatus = "submitted";
      main.dataset.closing=String(closing);main.dataset.waiting="false";
      get("guest-progress").value=status.answered??get("guest-progress").value;
      main.dataset.spokenCount=String(status.spoken_count??status.answered??0);
      if(closing){setText(get("question-count"),"Complete");setText(get("question-text"),"Thanks for your time. Let's review your interview.");}
      window.icSetCallPaused(true);
      window.dispatchEvent(new Event("ic:room-state"));
      if(!closing){location.replace(status.url);return;}
      const next=get("continue-feedback");next.hidden=false;
      let navigated=false,watchdog;
      const go=()=>{if(navigated)return;navigated=true;clearTimeout(watchdog);window.icStopClosing?.();window.icSetCallPaused(true);location.replace(status.url);};
      next.addEventListener("click",go,{once:true});watchdog=setTimeout(go,7000);
      Promise.resolve(window.icPlayClosing?.()).then(go,go);
      return;
    }
    const planPreparing=status.plan_status==="pending", turnPreparing=status.question_preparing===true;
    const waiting=Boolean(status.waiting||planPreparing||turnPreparing);
    main.dataset.planPreparing=String(planPreparing);
    main.dataset.voicePrefetchIndex=Number.isInteger(status.voice_prefetch_index)?String(status.voice_prefetch_index):"";
    answer.disabled = submit.disabled = start.disabled = waiting;
    main.dataset.spokenCount=String(status.spoken_count??status.answered);
    main.dataset.waiting = String(waiting);
    main.setAttribute("aria-busy", String(waiting));
    get("guest-progress").max = status.total;
    get("guest-progress").value = status.answered;
    main.dataset.reviewing = String(status.reviewing || 0);
    const skeleton=get("ic-plan-skeleton"),fallbackNote=get("ic-plan-fallback");
    if(skeleton)skeleton.hidden=!planPreparing;
    if(fallbackNote)fallbackNote.hidden=!status.fallback||waiting;
    if(!planPreparing){planWaitStarted=null;if(planRetry)planRetry.hidden=true;}
    if (waiting) {
      if(planPreparing){
        planWaitStarted??=Date.now();
        if(Date.now()-planWaitStarted>=65000){
          if(skeleton)skeleton.hidden=true;
          get("question-text").textContent="Interview preparation is taking longer than expected.";
          if(planRetry)planRetry.hidden=false;
          return;
        }
      }
      get("question-text").textContent = planPreparing?"Preparing your interview...":"Preparing your next question...";
      get("question-source").textContent = "";
      setTimeout(refresh, 1100);
      return;
    }
    main.dataset.leadIn=((status.answered===status.total-1?"One last question. ":"")+(typeof status.lead_in==="string"?status.lead_in:"")).trim();
    setText(get("question-text"),status.question);
    setText(get("question-count"),(document.body.dataset.stitchExact==="live"?"Q":"Question ") + (status.answered + 1) + " of " + status.total);
    get("guest-progress").value = status.answered;
    get("question-source").textContent = status.kind==="follow-up"?"Follow-up question":status.kind==="closing"?"Closing question":status.source==="practice"?(status.article_practice?"Article discussion":"Role discussion"):status.source==="adaptive"?"Live follow-up":"Reference question";
    const previous = question;
    question = status.answered;
    if(previous!==question){timedOut=null;main.dataset.timedExpired="false";}
    clockFrom(status);
    checkClock();
    window.dispatchEvent(new Event("ic:room-state"));
    if (previous !== question && previous !== null) window.dispatchEvent(new Event("ic:answer-saved"));
  }

  async function refresh() {
    if(stopped||inFlight||clockRequest||refreshRequest)return;
    if(!navigator.onLine){interrupt("You're offline. Reconnect to verify your saved interview.");return;}
    if(recovering&&sessionRetry)sessionRetry.disabled=true;
    refreshRequest=(async()=>{
      try{
        const status=await api(endpoint,undefined,10000);
        if(!navigator.onLine){interrupt("Connection lost. Reconnect to verify your saved interview.");return;}
        const wasRecovery=recovering;
        if(wasRecovery&&!status.finished&&Number(status.answered)!==Number(get("guest-progress").value)){
          // The server progressed, but a lost response or another tab may have
          // submitted or skipped a turn. Load server-rendered saved turns rather
          // than treating the local transcript as a confirmed answer.
          stopped=true;clearInterval(clockLoop);answer.value="";voiceCapture=null;dictation=null;
          main.dataset.saving="false";answer.dispatchEvent(new Event("input"));
          window.dispatchEvent(new Event("ic:room-state"));location.reload();return;
        }
        recovering=false;delete main.dataset.recovering;
        if(sessionRetry)sessionRetry.hidden=true;
        if(wasRecovery){answer.readOnly=false;finish.disabled=false;}
        update(status);
        if(wasRecovery&&!stopped){
          message.textContent=answer.value.trim()?"Session synced. Resume the call and submit your captured answer if time remains.":"Session synced. Resume the call when ready. Your saved answers remain available.";
          window.dispatchEvent(new Event("ic:room-state"));
        }
      }catch(error){
        main.dataset.waiting="false";
        interrupt(error.status===404||error.status===401||error.status===403?error.message:"Could not verify your interview. Retry connection before continuing. Saved answers are not changed.");
      }finally{refreshRequest=null;if(sessionRetry)sessionRetry.disabled=false;if(recovering)lockRecovery();}
    })();
    return refreshRequest;
  }

  window.addEventListener("ic:live-caption", event => {
    captions.hidden = !event.detail;
    setText(captions,event.detail);
  });
  window.addEventListener("ic:dictation-complete", event => { dictation = event.detail; });

  function lighting() {
    const video = get("camera-preview");
    if (video.hidden || !video.srcObject || video.readyState < 2) return null;
    const canvas = document.createElement("canvas");
    canvas.width = 24;
    canvas.height = 16;
    try {
      const ctx = canvas.getContext("2d", {willReadFrequently: true});
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
      let sum = 0;
      for (let index = 0; index < data.length; index += 4) {
        sum += .2126 * data[index] + .7152 * data[index + 1] + .0722 * data[index + 2];
      }
      const average = sum / (data.length / 4);
      return average < 55 ? "dim" : average > 215 ? "bright" : "moderate";
    } catch {
      return null;
    }
  }


  form.addEventListener("submit", async event => {
    event.preventDefault();
    const text = answer.value.trim();
    if (!text || inFlight || recovering || question === null || answer.disabled) return;
    if(main.dataset.cameraRequired&&!window.ICCamera?.ready()){message.textContent="Reconnect your camera and resume before submitting.";return;}
    if(timed&&(!voiceCapture||voiceCapture.text!==text)){message.textContent="Speak your answer into the microphone.";return;}
    inFlight = true;
    submit.disabled = finish.disabled = true;
    answer.readOnly = true;
    main.dataset.saving = "true";
    main.setAttribute("aria-busy","true");
    message.textContent = "Saving your answer…";
    let preparationNotice;
    try {
      if(timed)await startAnswerClock();
      if(recovering)return;
      if(main.dataset.fastInterview!=="true")preparationNotice=setTimeout(()=>{if(inFlight)message.textContent="Preparing your next question...";},150);
      const duration = dictation?.text === text ? Math.round(dictation.elapsedMs) : timed&&voiceCapture?.text===text?Math.round(voiceCapture.elapsedMs):null;
      const state = await api(endpoint + "/answer", {
        index: question, text, duration_ms: duration >= 1000 && duration <= 120000 ? duration : null,
        lighting: lighting(), ...(timed?{capture:"voice",source:window.ICCloudVoice?.pendingId()?"hosted_stt":"browser_stt",...(window.ICCloudVoice?.pendingId()?{pending_transcript_id:window.ICCloudVoice.pendingId()}:{}),camera_motion:window.ICCamera?.ready()?window.ICCameraLook?.latestMotion()||null:null}:{}),
      },20000);
      answer.value = "";
      dictation = null;voiceCapture=null;
      captions.textContent = "";
      captions.hidden = true;
      message.textContent = "";
      main.dataset.saving = "false";
      answer.readOnly = false;
      window.ICNotify?.success("Answer saved","Your spoken answer is saved.");update(state,true);
    } catch (error) {
      if(uncertain(error))interrupt("Could not confirm your answer. Checking the saved interview before retrying.");else message.textContent = error.message;
      if(!recovering&&timed&&main.dataset.timedExpired==="true"){if(error.message.includes("expired"))setTimeout(()=>window.dispatchEvent(new Event("ic:skip-turn")),0);else timedOut=null;}
    } finally {
      clearTimeout(preparationNotice);
      inFlight = false;
      main.dataset.saving = "false";
      if(main.dataset.waiting!=="true")main.setAttribute("aria-busy","false");
      answer.readOnly = false;
      finish.disabled = stopped;
      submit.disabled = answer.disabled || stopped;
      if(recovering)lockRecovery();
      window.dispatchEvent(new Event("ic:room-state"));recoverSoon();
    }
  });

  finish.addEventListener("click", async () => {
    if (inFlight || stopped || recovering) return;
    const confirmed=main.dataset.endConfirmed==="true";delete main.dataset.endConfirmed;
    if (!confirmed && answer.value.trim() && !confirm("End the interview without saving the current draft?")) return;
    inFlight = true;
    submit.disabled = finish.disabled = true;
    answer.readOnly = true;
    window.icSetCallPaused(true);
    try {
      update({...await api(endpoint + "/finish", {},10000), finished: true});
    } catch (error) {
      if(uncertain(error))interrupt("Could not confirm whether the interview ended. Checking your session.");else message.textContent = error.message;
      submit.disabled = answer.disabled;
      finish.disabled = false;
      answer.readOnly = false;
    } finally {
      inFlight = false;if(recovering)lockRecovery();recoverSoon();
    }
  });

  start.disabled = true;
  main.dataset.waiting="true";main.setAttribute("aria-busy","true");
  refresh();
})();
