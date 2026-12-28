(() => {
  "use strict";
  if (window.ICGuidedTour) return;
  // Only first-party onboarding state. No identifiers, account data, analytics or media.
  const key = "ic:guided-tour-seen:v1", finishedKey="ic:guided-tour-dismissed:v1", replayKey="ic:guided-tour-replay:v1", continuationKey="ic:guided-tour-continuation:v1";
  let shown = false, dismissed=false, active = null, index = 0, opener = null, highlightTimer = 0, highlighted = null;
  const step = (title, description, target = "", route = "", action = "") => ({title, description, target, route, action});
  const overview = [
    step("Welcome to InterviewCrest", "Practise speaking like a real interview, without creating an account first. Use the main navigation to explore Studio, Capabilities, Roles, Feedback and Articles.", "[data-shared-navbar] nav[aria-label='Primary navigation'], [data-shared-navbar] button[aria-controls], [data-shared-navbar]"),
    step("Start a free session", "Open Configure from the main Start Free Session or Start Practice action. No account is needed to try the interview.", "#main a[href='/guest/setup'], [data-public-practice]", "/guest/setup", "Open Configure"),
    step("Choose your interview", "Select a job title, experience level, one interview focus and a 1, 5 or 15-minute speaking budget. Choose the voice you want to hear.", "#roles", "/guest/setup", "Open Configure"),
    step("Check your devices", "Test your microphone, speaker and camera, then enable on-device English speech recognition. Enter Interview Room becomes available only when the required checks are ready.", "", "/interview/devices", "View device help"),
    step("Speak in the Live Room", "Start Call when ready. Listen to the interviewer, speak naturally and watch your captions. The answer timer starts when you speak. Submit manually or let the silence detector submit. Retry disconnected devices right in the room."),
    step("Review your Quick Score", "After answering, end the interview to see reference-based feedback, strengths and areas to practise. Cancel without answering and no report is created. A score is practice guidance, not a hiring prediction.", "#feedback", "/feedback", "Explore scoring"),
    step("Unlock the Full Report", "Sign up or sign in to open the same completed interview. Review question-by-question evidence, measurements where available and recommended practice. If a measurement is unavailable, the report tells you."),
    step("Track and prepare", "Use Interview History to revisit completed reports. Review comparable progress, adjust your profile and read interview articles before practising again.", "#guides", "/articles", "Browse articles"),
  ];
  const setup = [
    step("Choose the target role", "Search for your job title, or use a suggested role. Select a real match from the results.", "#guest-role-search"),
    step("Set your level and focus", "Choose your experience and one focus area so questions are relevant to the interview you want.", "#level-focus-heading"),
    step("Choose the duration", "Select the speaking budget that suits your practice. It is not a countdown through the setup or question playback.", "#mode-heading"),
    step("Choose the interviewer voice", "Select an English voice, preview it and listen for clear playback.", "#voice-settings-heading"),
    step("Test the required devices", "Check microphone input, speaker playback, camera preview and English speech recognition. If a check fails, follow the displayed instruction and retry.", "#device-heading"),
    step("Enter when ready", "Check the session summary. Enter Interview Room is enabled only after the required setup checks pass.", "#enter-room-btn"),
  ];
  const studio = [
    step("Start the interview", "Start Call begins the voice conversation after the required devices and speech recognition are ready. This tour does not start the call.", "#call-start"),
    step("Listen, then answer", "Listen to the current question. When it is your turn, speak naturally; the answer clock starts when speech is detected.", "#question-text"),
    step("Use the call controls", "Repeat a question, manage the microphone or captions and use Submit when your answer is ready. Silence can also submit your spoken answer.", "[aria-label='Call controls']"),
    step("Recover and finish", "Use Retry Camera or Retry Microphone here if a device disconnects. End Interview opens the score when answers exist; an empty interview is cancelled without a report.", "#header-end-btn"),
  ];
  const score = [
    step("Understand your score", "Your score reflects coverage of the reference criteria in your saved answers. It is not a hiring decision.", "#score-heading"),
    step("Inspect the feedback", "Explore analytics and question-by-question feedback. Review the strengths and improvements rather than focusing on a score alone.", "#analytics-heading"),
    step("Practise your next answer", "Use the recommended next steps to prepare. Sign in or create an account to open and keep this completed interview's Full Report.", "#next-steps-heading"),
  ];
  const report = [
    step("Read the report summary", "Start with the summary of your completed interview. Scores and evidence come from the saved session.", "#report-summary-card"),
    step("Explore the report categories", "Switch between analytics, breakdown, Four-Agent Review, delivery observations, question evidence and practice goals. Missing measurements are marked unavailable.", "#report-category-tabs, #report-sections-toggle"),
    step("Improve the next practice", "Use question evidence and recommendations to practise again. Compare only sessions that share a comparable reference plan.", "#category-questions, #report-sections-toggle"),
  ];
  const history = [
    step("Find your completed interviews", "Search the session archive and filter by duration. Only saved completed interviews appear here.", "#account-history-search"),
    step("Revisit feedback", "Open a session's available score or full report to review its evidence, then try the role again.", "#account-history-results"),
  ];
  const profile = [
    step("Manage your profile", "Use My Profile to review your activity and progress. Use Settings or Edit Profile to update personal information.", "#owner-profile, #profile-editor, #profile"),
    step("Control what you share", "Review the private preview and public sharing settings before publishing. Your private reports and account credentials remain protected.", "#public-sharing-panel, #privacy"),
  ];
  const auth = [
    step("Access your account", "Use the sign-in or account creation form. If you signed in from a completed guest interview, keep the same report context.", "#signin-heading, #signup-heading, #verify-heading, #forgot-heading, #reset-heading"),
    step("Verify and recover safely", "Email verification and password reset use a time-limited code or link. Follow the page instructions; never share a verification code or password."),
  ];
  const publicGuide = [
    step("Explore the page", "Use the page's headings, filters and links to discover preparation resources and learn how InterviewCrest works.", "#main h1, #help-center, main h1"),
    step("Start your own practice", "You can return to Configure Interview when ready. You do not need to create an account to try a guest session.", "", "/guest/setup", "Open Configure"),
  ];
  function getSteps() {
    const p=location.pathname;
    if(p==="/")return overview;
    if(document.getElementById("guest-report"))return report;
    if(document.getElementById("guest-score"))return score;
    if(document.getElementById("history-archive"))return history;
    if(document.getElementById("owner-profile")||document.getElementById("profile-workspace"))return profile;
    if(p==="/guest/setup")return setup;
    if(p.startsWith("/guest/studio/"))return studio;
    if(p.startsWith("/guest/score/"))return score;
    if(p.startsWith("/guest/report/"))return report;
    if(p==="/guest/history"||p==="/my-progress")return history;
    if(p.startsWith("/profile")||p==="/settings")return profile;
    if(["/login","/register","/verify-email","/forgot-password","/reset-password"].includes(p))return auth;
    if(p==="/role-tracks")return [
      step("Find your role", "Search the available role tracks, then review sample interview topics.", "#role-track-search"),
      step("Start a matching interview", "Open a role's practice link to carry that selection into Configure.", "#roles-grid"),
    ];
    if(p==="/features")return [
      step("Explore interview capabilities", "Review voice practice, adaptive questions and feedback with the interactive capability panels.", "#capabilities-page"),
      step("Understand the review", "Inspect the review examples to learn which measurements may be available and what they mean.", "#agent-detail-panel"),
    ];
    if(p==="/feedback")return [
      step("Explore a sample rubric", "Select a role example to see how evidence, reference coverage and suggested improvements are displayed.", "#rubric-explorer"),
      step("Try the real evaluation", "Practice an interview to receive feedback derived from your own saved answers.", "", "/guest/setup", "Open Configure"),
    ];
    if(p==="/articles")return [
      step("Find preparation articles", "Search practical interview guides and filter by category.", "#article-search"),
      step("Read and practise", "Choose a guide to read its examples and launch a related interview.", "#articles-grid"),
    ];
    if(p.startsWith("/articles/"))return [
      step("Read the guide", "Use the guide headings, examples and checklist to understand the interview technique.", "#guide-header"),
      step("Review the checklist", "Use the outline to prepare your next spoken answer. Practice links retain the article context.", "#outline-checklist, #checklist"),
    ];
    return publicGuide;
  }
  function inActiveRoom() {
    if(!location.pathname.startsWith("/guest/studio/"))return false;
    const main=document.querySelector(".call-stage");
    return !main || !["","idle","ready","inactive","not-started"].includes(main.dataset.callState||"") || main.dataset.callStarting==="true" || main.dataset.closing==="true" || main.dataset.sessionStatus==="submitted";
  }
  function allowsTourPreferences(){try{const consent=JSON.parse(localStorage.getItem("ic:cookie-consent:v1")||sessionStorage.getItem("ic:cookie-consent:v1")||"null");return consent?.choice==="preferences" && consent.expires>Date.now();}catch{return false;}}
  function seen() {
    if(shown)return true;
    try{if(allowsTourPreferences()&&localStorage.getItem(key)==="1")return true;}catch{}
    try{return sessionStorage.getItem(key)==="1";}catch{return false;}
  }
  function isDismissed(){if(dismissed)return true;try{if(allowsTourPreferences()&&localStorage.getItem(finishedKey)==="1")return true;}catch{}try{return sessionStorage.getItem(finishedKey)==="1";}catch{return false;}}
  const tipsKey="ic:guided-tour-hide-tips:v1";let hiddenTips=null;
  function tipsHidden(){if(hiddenTips!==null)return hiddenTips;try{if(allowsTourPreferences()&&localStorage.getItem(tipsKey)==="1")return true;}catch{}try{return sessionStorage.getItem(tipsKey)==="1";}catch{return false;}}
  function setTipsHidden(value){hiddenTips=Boolean(value);try{if(value)sessionStorage.setItem(tipsKey,"1");else sessionStorage.removeItem(tipsKey);}catch{}try{if(value&&allowsTourPreferences())localStorage.setItem(tipsKey,"1");else localStorage.removeItem(tipsKey);}catch{}}
  function markDismissed(){dismissed=true;try{if(allowsTourPreferences())localStorage.setItem(finishedKey,"1");}catch{}try{sessionStorage.setItem(finishedKey,"1");}catch{}}
  function markSeen() {
    shown=true;
    // The flag solely suppresses an unsolicited onboarding prompt; no tracking.
    // If optional preferences are declined, use session storage only.
    if(allowsTourPreferences())try{localStorage.setItem(key,"1");}catch{}
    try{sessionStorage.setItem(key,"1");}catch{}
  }
  const make = (tag,cls,text="")=>{const el=document.createElement(tag);if(cls)el.className=cls;if(text)el.textContent=text;return el;};
  const button = (text,cls,action)=>{const b=make("button",cls,text);b.type="button";b.addEventListener("click",action);return b;};
  function visibleTarget(selector) {
    if(!selector)return null;
    for(const part of selector.split(",")){
      const candidate=[...document.querySelectorAll(part.trim())].find(el=>el.getClientRects().length&&!el.closest("[hidden]")&&getComputedStyle(el).visibility!=="hidden");
      if(candidate)return candidate;
    }
    return null;
  }
  function clearHighlight(){
    clearTimeout(highlightTimer);highlighted?.classList.remove("ic-tour-highlight");highlighted=null;
  }
  function showTarget(){
    const target=visibleTarget(active?.[index]?.target);
    if(!target)return;
    closeTour(false);clearHighlight();
    highlighted=target;target.classList.add("ic-tour-highlight");
    target.scrollIntoView({block:"center",behavior:"instant"});
    if(!target.matches("button,input,select,textarea,a[href],[tabindex]"))target.setAttribute("tabindex","-1");
    if(!target.disabled)target.focus({preventScroll:true});
    highlightTimer=setTimeout(clearHighlight,5000);
  }
  function closeTour(restore=true){
    markSeen();markDismissed();clearHighlight();
    const dialog=document.getElementById("ic-tour-dialog");
    if(dialog?.open)dialog.close();
    dialog?.remove();document.getElementById("ic-tour-dimmer")?.remove();active=null;
    if(restore&&opener?.isConnected)opener.focus({preventScroll:true});
    opener=null;
  }
  function positionCoachmark(scroll){
    const dlg=document.getElementById("ic-tour-dialog");if(!dlg?.open||!active)return;
    clearHighlight();
    const card=dlg.querySelector(".ic-tour-card");
    card?.style.removeProperty("max-height");
    for(const prop of ["left","top","inset","margin","--ic-tour-arrow-offset"])dlg.style.removeProperty(prop);
    dlg.removeAttribute("data-arrow-side");
    document.getElementById("ic-tour-dimmer")?.style.removeProperty("clip-path");
    const target=visibleTarget(active[index].target);if(!target)return;
    let anchor=target;
    if(!target.matches("button,input,a,select,textarea,h1,h2,h3,nav")&&(target.offsetHeight>160||target.offsetWidth>innerWidth*.85)){
      anchor=target.querySelector("h1,h2,h3,button,a")||target;
    }
    if(scroll)anchor.scrollIntoView({block:"center",inline:"nearest",behavior:"instant"});
    // Marker is used for position/QA only; intentionally no visual ring or spotlight.
    highlighted=anchor;anchor.classList.add("ic-tour-highlight");
    const w=innerWidth,h=innerHeight,margin=12,gap=14;
    const clamp=(value,min,max)=>Math.min(Math.max(value,min),Math.max(min,max));
    let a=anchor.getBoundingClientRect(),r=dlg.getBoundingClientRect();
    const fit=()=>{
      const y=clamp(a.top+(a.height-r.height)/2,margin,h-r.height-margin);
      const x=clamp(a.left+(a.width-r.width)/2,margin,w-r.width-margin);
      const positions=[];
      if(a.right+gap+r.width<=w-margin)positions.push([a.right+gap,y,"left"]);
      if(a.left-gap-r.width>=margin)positions.push([a.left-gap-r.width,y,"right"]);
      if(a.bottom+gap+r.height<=h-margin)positions.push([x,a.bottom+gap,"top"]);
      if(a.top-gap-r.height>=margin)positions.push([x,a.top-gap-r.height,"bottom"]);
      return positions.find(([l,t])=>l>=margin&&t>=margin&&l+r.width<=w-margin+1&&t+r.height<=h-margin+1&&!(l<a.right&&l+r.width>a.left&&t<a.bottom&&t+r.height>a.top));
    };
    let placement=fit();
    // If the card doesn't fit, move the real target toward a free viewport edge
    // before choosing a position. Never click or mutate the target.
    if(!placement){
      const header=document.querySelector("[data-shared-navbar]"),head=header?.getBoundingClientRect();
      const stickyTop=head&&head.top<=2&&head.bottom<h/3?Math.max(margin,head.bottom+gap):margin;
      const preferredTop=Math.min(stickyTop,h/3);
      const delta=a.top-preferredTop;
      if(Math.abs(delta)>1){
        window.scrollBy({top:delta,behavior:"instant"});a=anchor.getBoundingClientRect();placement=fit();
      }
    }
    // A short viewport may still not fit the full coachmark. Dock into the
    // largest clear vertical space and let the card scroll; omit the arrow.
    if(!placement&&card){
      const above=Math.max(0,a.top-gap-margin),below=Math.max(0,h-margin-a.bottom-gap);
      const down=below>=above,space=down?below:above;
      if(space>=88){
        const dockHeight=Math.floor(space);card.style.maxHeight=dockHeight+"px";r={width:r.width,height:Math.min(r.height,dockHeight)};
        const x=clamp(a.left+(a.width-r.width)/2,margin,w-r.width-margin);
        placement=[x,down?a.bottom+gap:a.top-gap-r.height,""];
      }
    }
    if(!placement){
      // Extremely large/fixed targets can consume nearly the whole viewport.
      // Do not claim an arrow points accurately from an overlapping fallback.
      const above=Math.max(0,a.top),below=Math.max(0,h-a.bottom);
      const down=below>=above;
      if(card){const dockHeight=Math.max(88,Math.min(h-2*margin,Math.floor(h*.45)));card.style.maxHeight=dockHeight+"px";r={width:r.width,height:Math.min(r.height,dockHeight)};}
      placement=[clamp((w-r.width)/2,margin,w-r.width-margin),down?h-r.height-margin:margin,""];
    }
    const [left,top,side]=placement,safeTop=clamp(top,margin,h-r.height-margin);
    dlg.style.inset="auto";dlg.style.margin="0";dlg.style.left=left+"px";dlg.style.top=safeTop+"px";
    if(side){
      const offset=(side==="left"||side==="right")?clamp(a.top+a.height/2-safeTop,18,r.height-18):clamp(a.left+a.width/2-left,18,r.width-18);
      dlg.dataset.arrowSide=side;dlg.style.setProperty("--ic-tour-arrow-offset",offset+"px");
    }
  }
  let selectedTour="";
  function render(){
    const dlg=document.getElementById("ic-tour-dialog");
    if(!dlg||!active)return;
    const s=active[index];dlg.replaceChildren();
    const card=make("div","ic-tour-card"),topline=make("div","ic-tour-topline");
    const cluster=make("div","ic-tour-chips");
    const labels={start:"Tour 1 \u00b7 Setup",studio:"Tour 2 \u00b7 Live",report:"Tour 3 \u00b7 Results"};
    cluster.append(make("span","ic-tour-kicker",labels[selectedTour]||"Guided tour"),make("span","ic-tour-count",(index+1)+" of "+active.length));
    const hide=button("","ic-tour-hide",()=>closeTour());
    hide.setAttribute("aria-label","Hide tour");hide.append(icon("close"),make("span","","Hide"));
    topline.append(cluster,hide);
    const title=make("h2","ic-tour-title",s.title);title.id="ic-tour-title";title.tabIndex=-1;
    const description=make("p","ic-tour-description",s.description);description.id="ic-tour-description";
    const links=make("div","ic-tour-links");
    if(visibleTarget(s.target))links.append(button("Show on this page","ic-tour-link",showTarget));
    if(s.route)links.append(button(s.action||"Open page","ic-tour-link",()=>{
      // Continue only at an explicitly chosen safe public destination. No
      // interview starts or protected session navigation is performed by the tour.
      const continueHere=(selectedTour==="start"&&s.route==="/guest/setup")||(selectedTour==="report"&&s.route==="/feedback");
      if(continueHere)try{sessionStorage.setItem(continuationKey,JSON.stringify({path:s.route,tour:selectedTour,until:Date.now()+30000}));}catch{}
      closeTour(false);location.assign(s.route);
    }));
    const preference=make("label","ic-tour-preference");
    const checkbox=make("input","ic-tour-preference-input");checkbox.type="checkbox";checkbox.checked=tipsHidden();
    checkbox.addEventListener("change",()=>setTipsHidden(checkbox.checked));
    preference.append(checkbox,make("span","","Don't show tour tips again"));
    const footer=make("div","ic-tour-controls");
    const skip=button("Skip tour","ic-tour-skip",()=>closeTour());
    const pager=make("div","ic-tour-pager");
    const back=button("Back","ic-tour-secondary",()=>{if(index>0){index--;render();}});
    back.disabled=index===0;
    const next=button(index===active.length-1?"Done":"Next","ic-tour-primary",()=>{if(index===active.length-1)closeTour();else{index++;render();}});
    if(index!==active.length-1)next.append(icon("arrow"));
    pager.append(back,next);footer.append(skip,pager);
    card.append(topline,title,description,links,preference,footer);dlg.append(card);
    title.focus({preventScroll:true});positionCoachmark(true);
  }
  function openTour(steps=getSteps(),source){
    if(inActiveRoom()||document.querySelector("dialog[open]"))return;
    markSeen();document.getElementById("ic-tour-welcome")?.remove();
    opener=source||document.activeElement;
    active=steps;index=0;
    const dlg=make("dialog","ic-tour-dialog");dlg.id="ic-tour-dialog";
    dlg.setAttribute("aria-labelledby","ic-tour-title");dlg.setAttribute("aria-describedby","ic-tour-description");
    dlg.addEventListener("cancel",e=>{e.preventDefault();closeTour();});
    const dimmer=make("div","ic-tour-dimmer");dimmer.id="ic-tour-dimmer";dimmer.setAttribute("aria-hidden","true");
    document.body.append(dimmer,dlg);render();
    try{dlg.showModal();dlg.querySelector("h2")?.focus({preventScroll:true});positionCoachmark(true);}catch{closeTour();}
  }
  // Three independent tours, matching the owner-approved chooser. No sample session is created.
  const tourOptions=[
    {id:"start",title:"Get Started",duration:"About 30 sec",icon:"play",description:"Choose your role, check your devices and prepare a free guest session.",steps:()=>[
      step("Get Started: start a free session","Use Start Free Session or Start Practice to open Configure. You can try an interview without an account.","#main a[href='/guest/setup'], [data-public-practice]","/guest/setup","Open Configure"),
      step("Choose your interview","Select a job title, experience level, focus and speaking budget, then choose an English interviewer voice.","#roles a[href*='/guest/setup'], #roles","/guest/setup","Open Configure"),
      step("Check your devices","Test your microphone, speaker and camera, then enable on-device English speech recognition before entering the room.","","/interview/devices","View device help"),
      step("Enter when ready","On Configure, check the session summary. Enter Interview Room is available after all required checks pass. Open Configure to see its actual controls.","","/guest/setup","Open Configure"),
    ]},
    {id:"studio",title:"Live Interview",duration:"About 40 sec",icon:"mic",description:"Learn the question flow, live captions, answer timing and auto-submit controls.",steps:()=>[
      step("Live Interview: how the room works","When your real session is ready, Start Call begins the conversation. This guide does not create an interview or request camera or microphone access.","nav[aria-label='Primary navigation'] a[href='/guest/setup'], #main a[href='/guest/setup'], [data-public-practice]","/guest/setup","Open Configure"),
      step("Listen, then answer","Listen to the current question, then speak naturally when it is your turn. The answer clock starts when speech is detected."),
      step("Use live captions and controls","Watch the transcript, Repeat a question, manage microphone or captions and submit verbally captured answers by button or silence detection."),
      step("Recover and finish","Retry disconnected devices in the room. End Interview opens the score after a saved answer. A session with no answer is cancelled, not scored."),
    ]},
    {id:"report",title:"Results & Progress",duration:"About 30 sec",icon:"insights",description:"Understand reference feedback, the Four-Agent Review and comparable practice progress.",steps:()=>[
      step("Results & Progress: understand feedback","InterviewCrest compares saved answers with the reference criteria, not hiring outcomes. See the scoring examples to understand evidence, strengths and improvements.","#feedback","/feedback","Explore scoring"),
      step("Review your Quick Score","End a real interview after answering to receive the session's score and feedback. An empty or cancelled session has no report."),
      step("Open the Full Report","Sign in or create an account to keep that same completed interview. Review question evidence and available Four-Agent observations; missing measurements are marked unavailable."),
      step("Track comparable practice","Use Interview History and Profile to revisit your saved reports and compare similar completed sessions."),
    ]},
  ];
  function icon(name,cls=""){
    const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");svg.setAttribute("class",cls);svg.setAttribute("fill","none");svg.setAttribute("stroke","currentColor");svg.setAttribute("stroke-width","1.8");svg.setAttribute("stroke-linecap","round");svg.setAttribute("stroke-linejoin","round");
    const paths={play:["M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20Z","m10 8 6 4-6 4V8Z"],mic:["M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3Z","M5 10v1a7 7 0 0 0 14 0v-1","M12 18v4m-3 0h6"],insights:["M3 3v18h18","m5 12 4-4 4 3 5-7","M18 7h3v3"],close:["m6 6 12 12M18 6 6 18"],check:["m5 12 5 5L20 7"],arrow:["M5 12h14m-6-6 6 6-6 6"]};
    for(const d of paths[name]||[]){const path=document.createElementNS(ns,"path");path.setAttribute("d",d);svg.append(path);}
    return svg;
  }
  function shield(){
    const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");svg.setAttribute("viewBox","0 0 36 38");svg.setAttribute("aria-hidden","true");svg.setAttribute("class","ic-chooser-shield");
    const path=(d,fill)=>{const p=document.createElementNS(ns,"path");p.setAttribute("d",d);p.setAttribute("fill",fill);svg.append(p);};
    path("M18 1.5L32.5 9.2V22.8C32.5 29.6 25.9 34.9 18 36.8C10.1 34.9 3.5 29.6 3.5 22.8V9.2L18 1.5Z","#0F2D6B");
    path("M18 1.5L32.5 9.2V22.8C32.5 29.6 25.9 34.9 18 36.8V1.5Z","#1E40AF");
    [[10.2,16.5,6.5],[14.1,12.5,10.5],[18,9.5,13.5],[21.9,12.5,10.5],[25.8,16.5,6.5]].forEach(([x,y,h])=>{const r=document.createElementNS(ns,"rect");r.setAttribute("x",x);r.setAttribute("y",y);r.setAttribute("width","2.4");r.setAttribute("height",h);r.setAttribute("rx","1.2");r.setAttribute("fill","#FFF");svg.append(r);});
    return svg;
  }
  let chooserOpener=null,consentDecision="",pendingChooser=null;
  function hasCookieDecision(){
    if(consentDecision)return true;
    try{const c=JSON.parse(localStorage.getItem("ic:cookie-consent:v1")||sessionStorage.getItem("ic:cookie-consent:v1")||"null");return ["preferences","essential"].includes(c?.choice)&&c.expires>Date.now();}catch{return false;}
  }
  function closeChooser(restore=true,dismiss=true){
    const dlg=document.getElementById("ic-tour-chooser");if(!dlg)return;
    if(dismiss){markSeen();markDismissed();}
    if(dlg.open)dlg.close();dlg.remove();document.getElementById("ic-tour-dimmer")?.remove();
    if(restore&&chooserOpener?.isConnected)chooserOpener.focus({preventScroll:true});
    chooserOpener=null;
  }
  function openChooser(source,manual=false){
    if(inActiveRoom()||document.querySelector("dialog[open]"))return;
    if(!hasCookieDecision()&&document.querySelector('[aria-label="Your cookie preferences"]')){
      if(manual){pendingChooser=source||true;window.ICNotify?.info("Choose cookie preferences","Choose your cookie preference first. The tour chooser will open next.");}
      return;
    }
    if(!manual&&!hasCookieDecision())return;
    markSeen();chooserOpener=source||document.activeElement;
    const dlg=make("dialog","ic-tour-chooser");dlg.id="ic-tour-chooser";dlg.setAttribute("aria-labelledby","ic-tour-chooser-title");dlg.setAttribute("aria-describedby","ic-tour-chooser-desc");
    const head=make("header","ic-chooser-header"),copy=make("div","ic-chooser-copy"),brand=make("div","ic-chooser-brand");
    brand.append(shield(),make("span","ic-chooser-badge","Welcome to InterviewCrest"));
    const title=make("h2","ic-chooser-title","Which quick tour would you like to see?");title.id="ic-tour-chooser-title";
    const desc=make("p","ic-chooser-desc","Pick one topic below and we will guide you through just that part.");desc.id="ic-tour-chooser-desc";
    copy.append(brand,title,desc);
    const close=button("","ic-chooser-close",()=>closeChooser());close.setAttribute("aria-label","Close tour chooser");close.append(icon("close"));head.append(copy,close);
    const group=make("div","ic-chooser-options");group.setAttribute("role","radiogroup");group.setAttribute("aria-label","Choose a guided tour");
    const footer=make("footer","ic-chooser-footer"),skip=button("Skip, I'll explore myself","ic-chooser-skip",()=>closeChooser());
    let chosen=0;const cards=[],label=make("span","","Start Get Started Tour");
    const launch=button("","ic-chooser-launch",()=>{const selected=tourOptions[chosen],source=chooserOpener;selectedTour=selected.id;closeChooser(false);openTour(selected.steps(),source);});
    launch.append(label,icon("arrow"));footer.append(skip,launch);
    function choose(i,focus=false){chosen=i;cards.forEach((card,n)=>{card.setAttribute("aria-checked",String(n===i));card.tabIndex=n===i?0:-1;});label.textContent="Start "+tourOptions[i].title+" Tour";if(focus)cards[i].focus({preventScroll:true});}
    tourOptions.forEach((option,i)=>{
      const card=button("","ic-chooser-option",()=>choose(i));card.dataset.tour=option.id;card.setAttribute("role","radio");card.setAttribute("aria-label",option.title);card.setAttribute("aria-describedby","ic-chooser-detail-"+option.id);
      const badge=make("span","ic-chooser-icon");badge.append(icon(option.icon));
      const cardText=make("div","ic-chooser-option-copy"),row=make("div","ic-chooser-option-title");row.append(make("span","",String(i+1)+". "+option.title),make("span","ic-chooser-duration",option.duration));
      const detail=make("p","ic-chooser-option-desc",option.description);detail.id="ic-chooser-detail-"+option.id;
      cardText.append(row,detail);
      const check=make("span","ic-chooser-check");check.append(icon("check"));card.append(badge,cardText,check);cards.push(card);group.append(card);
      card.addEventListener("keydown",e=>{let next=null;if(["ArrowRight","ArrowDown"].includes(e.key))next=(chosen+1)%cards.length;else if(["ArrowLeft","ArrowUp"].includes(e.key))next=(chosen+cards.length-1)%cards.length;else if(e.key==="Home")next=0;else if(e.key==="End")next=cards.length-1;if(next!==null){e.preventDefault();choose(next,true);}});
    });
    choose(0);dlg.append(head,group,footer);dlg.addEventListener("cancel",e=>{e.preventDefault();closeChooser();});
    const dimmer=make("div","ic-tour-dimmer");dimmer.id="ic-tour-dimmer";dimmer.setAttribute("aria-hidden","true");
    document.body.append(dimmer,dlg);
    try{dlg.showModal();cards[0].focus({preventScroll:true});}catch{closeChooser(false,false);}
  }
  function welcome(firstLogin=false){
    if(location.pathname!=="/"||isDismissed()||tipsHidden()||(!firstLogin&&seen())||!hasCookieDecision())return;
    openChooser(replay,false);
  }
  let replay=null;
  let accountObserver=null;
  function mount(){
    const p=location.pathname;
    accountObserver?.disconnect();accountObserver=null;
    document.getElementById("ic-tour-settings-card")?.remove();
    document.getElementById("ic-tour-replay")?.remove();
    replay=null;
    if(p==="/"){
      let force=false;try{force=sessionStorage.getItem(replayKey)==="1";sessionStorage.removeItem(replayKey);}catch{}
      if(force)openChooser(null,true);else welcome();
      const nav=document.querySelector("[data-account-state]");
      if(nav){
        const confirmLogin=()=>{if(nav.dataset.accountState==="authenticated"&&!active)welcome(true);};
        confirmLogin();accountObserver=new MutationObserver(confirmLogin);accountObserver.observe(nav,{attributes:true,attributeFilter:["data-account-state"]});
      }
    }
    // Replay controls never appear on other pages. A chosen public guide can
    // continue only through the explicit link selected within that tour.
    let next=null;try{next=JSON.parse(sessionStorage.getItem(continuationKey)||"null");sessionStorage.removeItem(continuationKey);}catch{}
    if(next?.until>Date.now()&&next.path===p&&!inActiveRoom()){
      const steps=next.tour==="start"&&p==="/guest/setup"?setup:next.tour==="report"&&p==="/feedback"?getSteps():null;
      if(steps){
        selectedTour=next.tour;
        const deadline=Date.now()+2500;
        const resume=()=>{
          if(location.pathname!==p||document.querySelector("dialog[open]")||inActiveRoom())return;
          if((!document.documentElement.hasAttribute("data-ic-page-boot")&&visibleTarget(steps[0]?.target))||Date.now()>=deadline){openTour(steps);return;}
          setTimeout(resume,90);
        };
        resume();
      }
    }
  }
  function replayFromMenu(source){
    if(inActiveRoom()){
      window.ICNotify?.info("Tour unavailable during a call","Finish or end the current interview before taking the tour.");
      return;
    }
    if(location.pathname==="/"){openChooser(source,true);return;}
    try{sessionStorage.setItem(replayKey,"1");location.assign("/");}
    catch{openChooser(source,true);}
  }
  window.ICGuidedTour={mount,replayFromMenu};
  let resizeFrame=0;addEventListener("resize",()=>{cancelAnimationFrame(resizeFrame);resizeFrame=requestAnimationFrame(()=>{positionCoachmark(false);resizeFrame=requestAnimationFrame(()=>positionCoachmark(false));});},{passive:true});
  addEventListener("ic:cookie-consent",e=>{consentDecision=e.detail?.choice||"";try{if(e.detail?.choice==="preferences"){if(shown)localStorage.setItem(key,"1");if(isDismissed())localStorage.setItem(finishedKey,"1");if(tipsHidden())localStorage.setItem(tipsKey,"1");}else if(e.detail?.choice==="essential"){localStorage.removeItem(key);localStorage.removeItem(finishedKey);localStorage.removeItem(tipsKey);}}catch{}if(pendingChooser){const source=pendingChooser;pendingChooser=null;openChooser(source===true?replay:source,true);}else if(location.pathname==="/"){welcome(document.querySelector("[data-account-state=authenticated]")!==null);}});
  addEventListener("ic:public-unmount",()=>{if(active)closeTour(false);if(document.getElementById("ic-tour-chooser"))closeChooser(false,false);clearHighlight();});
  addEventListener("ic:public-mounted",mount);
  addEventListener("pageshow",e=>{if(e.persisted){if(active)closeTour(false);if(document.getElementById("ic-tour-chooser"))closeChooser(false,false);mount();}});
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",mount,{once:true});else mount();
})();
