"""Browser contract for geometry skeleton readiness and asynchronous feedback lifecycle."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
LOADING=(ROOT/"app/static/stitch-loading.js").read_text(encoding="utf-8")
FEEDBACK=(ROOT/"app/static/ic-feedback-ui.js").read_text(encoding="utf-8")

def main():
    failures=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page(viewport={"width":390,"height":844})
        page.route("**/*",lambda route: route.abort())
        page.set_content('<main id="main" style="width:100%;height:500px"><h1>Destination A</h1><form><label>Value<input value="synthetic"></label></form></main>')
        result=page.evaluate("""async source=>{
          let release;const pending=new Promise(r=>release=r);
          Object.defineProperty(document,'fonts',{configurable:true,value:{ready:pending}});
          (0,eval)(source);
          await new Promise(requestAnimationFrame);await new Promise(requestAnimationFrame);
          const first=document.querySelector('.ic-content-skeleton');
          const pendingVisible=!!first;
          const hiddenInput=document.querySelector('#main input').value;
          release();for(let i=0;i<7;i++)await Promise.resolve();
          const immediate=!document.querySelector('.ic-content-skeleton');
          const restored=!document.querySelector('#main').hasAttribute('data-ic-content-skeleton');
          let release2;document.fonts.ready=new Promise(r=>release2=r);
          document.querySelector('#main').innerHTML='<h1>Destination B</h1><button style="width:220px;height:56px">Continue</button>';
          window.dispatchEvent(new Event('ic:public-mounted'));
          const second=document.querySelector('.ic-content-skeleton');
          const destinationOnly=!!second&&second!==first&&!first.isConnected&&second.textContent==='';
          release2();for(let i=0;i<7;i++)await Promise.resolve();
          const secondImmediate=!document.querySelector('.ic-content-skeleton');
          document.fonts.status='loaded';
          let geometryCalls=0;
          const original=HTMLElement.prototype.getBoundingClientRect;
          HTMLElement.prototype.getBoundingClientRect=function(){geometryCalls++;return original.call(this)};
          document.querySelector('#main').innerHTML='<h1>Warm destination</h1>'+('<p>Ready content</p>'.repeat(160));
          window.dispatchEvent(new Event('ic:public-mounted'));
          const warmNoSkeleton=!document.querySelector('.ic-content-skeleton');
          const warmNoScan=geometryCalls<=3;
          HTMLElement.prototype.getBoundingClientRect=original;
          return {pendingVisible,immediate,restored,destinationOnly,preserved:hiddenInput==='synthetic',secondImmediate,warmNoSkeleton,warmNoScan};
        }""",LOADING)
        print("SKELETON",result,flush=True)
        failures.extend("skeleton:"+k for k,v in result.items() if not v)
        page.close()
        page=browser.new_page(viewport={"width":390,"height":844})
        page.route("**/*",lambda route: route.abort())
        page.set_content('<main id="main"><form id="busy-form"><button>Save</button></form></main>')
        page.evaluate("source => (0,eval)(source)",FEEDBACK)
        page.locator("#busy-form").evaluate("el=>el.setAttribute('aria-busy','true')")
        page.wait_for_function("!document.querySelector('.ic-global-progress').hidden",timeout=1500)
        page.locator("#busy-form").evaluate("el=>el.remove()")
        page.wait_for_timeout(100)
        cleared=page.locator(".ic-global-progress").evaluate("el=>el.hidden")
        print("PROGRESS_REMOVAL",cleared,flush=True)
        if not cleared:failures.append("progress:stale when busy component removed")
        browser.close()
    assert not failures,failures
    print("PASS: actual skeleton readiness, destination identity, form preservation, progress removal.")
if __name__=="__main__":main()
