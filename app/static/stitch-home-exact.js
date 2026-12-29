
    (function () {
      const pills = document.querySelectorAll('.hero-role-pill');
      const levelPills = document.querySelectorAll('.hero-level-pill');
      const modePills = document.querySelectorAll('.hero-mode-pill');
      const trackLabel = document.getElementById('hero-track-label');
      const promptText = document.getElementById('hero-prompt-text');
      const focusTags = document.getElementById('hero-focus-tags');
      const startCtaLabel = document.querySelector('#hero-start-cta span:last-child');

      const data = {
        analyst: {
          track: 'Data Analyst · SQL & Metrics',
          question: '"How would you diagnose a sudden 15% drop in checkout conversion?"',
          tags: ['Funnel Segmentation', 'Metric Hygiene', 'Next Experiment']
        },
        swe: {
          track: 'Software Engineer · Systems & Coding',
          question: '"How would you prevent duplicate webhook processing under retries?"',
          tags: ['Idempotency', 'Trade-off Analysis', 'Failure Recovery']
        },
        product: {
          track: 'Product Manager · Strategy & Metrics',
          question: '"How would you diagnose a 12% drop in weekly active retention?"',
          tags: ['Root Cause', 'Metric Segmentation', 'Prioritization']
        },
        support: {
          track: 'Customer Support · Empathy & SLA',
          question: '"Walk through how you de-escalate a frustrated customer on a live call."',
          tags: ['Empathy', 'Clear Timeline', 'Ownership']
        }
      };

      pills.forEach(function (pill) {
        pill.addEventListener('click', function () {
          const key = pill.getAttribute('data-role');
          const d = data[key];
          if (!d) return;
          if (trackLabel) trackLabel.textContent = d.track;
          if (promptText) promptText.textContent = d.question;
          if (focusTags) {
            focusTags.innerHTML = d.tags.map(function (t) {
              return '<span class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-surface-white border border-border-hairline font-body text-label-sm text-ink">' +
                '<span class="material-symbols-outlined text-sm text-teal" aria-hidden="true">check_circle</span>' +
                '<span>' + t + '</span></span>';
            }).join('');
          }

          pills.forEach(function (p) {
            if (p === pill) {
              p.classList.add('bg-cobalt', 'text-surface-white');
              p.classList.remove('bg-surface-white', 'border', 'border-border-hairline', 'text-ink-muted', 'hover:text-ink');
            } else {
              p.classList.remove('bg-cobalt', 'text-surface-white');
              p.classList.add('bg-surface-white', 'border', 'border-border-hairline', 'text-ink-muted', 'hover:text-ink');
            }
          });
        });
      });

      levelPills.forEach(function (btn) {
        btn.addEventListener('click', function () {
          levelPills.forEach(function (b) {
            if (b === btn) {
              b.classList.add('bg-cobalt-soft', 'border-cobalt', 'text-cobalt');
              b.classList.remove('bg-canvas', 'border-border-hairline', 'text-ink-muted');
            } else {
              b.classList.remove('bg-cobalt-soft', 'border-cobalt', 'text-cobalt');
              b.classList.add('bg-canvas', 'border-border-hairline', 'text-ink-muted');
            }
          });
        });
      });

      modePills.forEach(function (btn) {
        btn.addEventListener('click', function () {
          const duration = btn.getAttribute('data-duration') || '5m';
          if (startCtaLabel) startCtaLabel.textContent = 'Start ' + duration + ' Session';
          modePills.forEach(function (b) {
            if (b === btn) {
              b.classList.add('bg-cobalt', 'text-surface-white');
              b.classList.remove('bg-canvas', 'border', 'border-border-hairline', 'text-ink');
            } else {
              b.classList.remove('bg-cobalt', 'text-surface-white');
              b.classList.add('bg-canvas', 'border', 'border-border-hairline', 'text-ink');
            }
          });
        });
      });

      const fbTabs = document.querySelectorAll('.fb-tab');
      const fbData = {
        analyst: {
          prompt: '"How would you diagnose a sudden 15% drop in checkout conversion?"',
          criteria: '3 sample criteria',
          score: '82',
          strength: 'Segmented funnel drop-off by device, traffic source, and payment step.',
          improve: 'Quantify baseline variance before recommending an experiment.'
        },
        swe: {
          prompt: '"How would you prevent duplicate webhook processing under retries?"',
          criteria: '3 sample criteria',
          score: '86',
          strength: 'Proposed idempotency keys with atomic database upsert checks.',
          improve: 'Mention key expiration TTLs and dead-letter queue handling.'
        },
        support: {
          prompt: '"Walk through how you de-escalate a frustrated customer on a live call."',
          criteria: '3 sample criteria',
          score: '74',
          strength: 'Acknowledged frustration early and confirmed the core issue.',
          improve: 'Give a concrete follow-up timeline before ending the call.'
        }
      };

      fbTabs.forEach(function (tab) {
        tab.addEventListener('click', function () {
          const d = fbData[tab.getAttribute('data-fb-role')];
          if (!d) return;
          document.getElementById('fb-prompt').textContent = d.prompt;
          document.getElementById('fb-criteria').textContent = d.criteria;
          document.getElementById('fb-score').textContent = d.score;
          document.getElementById('fb-bar').style.width = d.score + '%';
          document.getElementById('fb-strength').textContent = d.strength;
          document.getElementById('fb-improve').textContent = d.improve;
          fbTabs.forEach(function (t) {
            if (t === tab) {
              t.classList.add('bg-cobalt', 'text-surface-white');
              t.classList.remove('text-ink-muted', 'hover:text-ink');
            } else {
              t.classList.remove('bg-cobalt', 'text-surface-white');
              t.classList.add('text-ink-muted', 'hover:text-ink');
            }
          });
        });
      });
    })();

;(() => {
  const options=[...document.querySelectorAll('#ic-role-source option')];
  for(const anchor of document.querySelectorAll('[data-ic-role-name]')){
    const opt=options.find(o=>o.textContent.trim()===anchor.dataset.icRoleName);
    if(opt?.value) anchor.href='/guest/setup?role='+encodeURIComponent(opt.value);
  }
  const tabs=[...document.querySelectorAll('.fb-tab')];
  for(const tab of tabs){
    tab.type='button';tab.setAttribute('role','tab');tab.setAttribute('aria-selected',String(tab.classList.contains('bg-cobalt')));
    tab.addEventListener('click',()=>tabs.forEach(t=>t.setAttribute('aria-selected',String(t===tab))));
  }
})();

// Illustrative role rotation is independent of real interview state.
(() => {
  const preview=document.getElementById("ic-feedback-preview"), toggle=document.getElementById("ic-preview-toggle");
  if(!preview || !toggle || preview.dataset.rotationReady)return;
  preview.dataset.rotationReady="true";
  const tabs=[...preview.querySelectorAll(".fb-tab")], reduce=matchMedia("(prefers-reduced-motion: reduce)");
  let timer=0, visible=false, manual=false, rotating=false, hovered=false;
  const pause=()=>{clearTimeout(timer);timer=0;};
  function schedule(){
    pause();
    if(manual||reduce.matches||document.hidden||!visible||hovered||preview.contains(document.activeElement))return;
    timer=setTimeout(()=>{
      const index=tabs.findIndex(t=>t.getAttribute("aria-selected")==="true");
      rotating=true;tabs[(index+1)%tabs.length].click();rotating=false;
      schedule();
    },6500);
  }
  function update(){
    toggle.textContent=manual?"Play preview":"Pause preview";
    toggle.setAttribute("aria-pressed",String(manual));
    toggle.hidden=reduce.matches;
    schedule();
  }
  tabs.forEach(t=>t.addEventListener("click",()=>{
    if(!rotating){manual=true;update();}
    if(!reduce.matches)for(const el of preview.querySelectorAll("#fb-prompt,#fb-strength,#fb-improve"))el.animate([{opacity:.65},{opacity:1}],{duration:220});
  }));
  toggle.addEventListener("click",()=>{manual=!manual;update();});
  preview.addEventListener("pointerenter",e=>{if(e.pointerType==="mouse"){hovered=true;pause();}});
  preview.addEventListener("pointerleave",()=>{hovered=false;schedule();});
  preview.addEventListener("focusin",pause);
  preview.addEventListener("focusout",()=>setTimeout(schedule,0));
  const observer=new IntersectionObserver(entries=>{visible=entries[0].isIntersecting;schedule();},{threshold:.2});
  observer.observe(preview);
  document.addEventListener("visibilitychange",schedule);
  reduce.addEventListener("change",update);
  window.addEventListener("pagehide",pause);
  window.addEventListener("pageshow",schedule);
  update();
})();
