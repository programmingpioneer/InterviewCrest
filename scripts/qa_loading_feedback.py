"""A real delayed form submission gets branded and button-local progress;
instant controls, an HTTP failure and route completion do not retain it.
Disposable test app; no live provider calls or personal data.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import secrets
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from sqlalchemy import create_engine
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

BASE="https://testserver"
def main():
    with TemporaryDirectory(prefix='ic-loading-',ignore_cleanup_errors=True) as folder:
        path=Path(folder)/'fixture.sqlite';engine=create_engine('sqlite:///'+path.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(path,BASE);app.state.guest_agents=None
        with app.state.session_factory.begin() as db:db.add_all(Category(slug=k,name=v) for k,v in GUEST_ROLE_NAMES.items())
        with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            try:
                page=browser.new_page(viewport={'width':390,'height':844},reduced_motion='reduce');pending=[];assets={};errors=[]
                page.on('pageerror',lambda e:errors.append(type(e).__name__))
                page.add_init_script("try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}));sessionStorage.setItem('ic:guided-tour-dismissed:v1','1')}catch{}")
                def respond(r):
                    q=r.request;u=urlsplit(q.url)
                    if u.hostname!='testserver':return r.abort()
                    if u.path.startswith('/v2-static/') and q.url in assets:return r.fulfill(**assets[q.url])
                    if u.path=='/api/v1/auth/register' and q.method=='POST':pending.append(r);return
                    res=client.request(q.method,u.path+('?' +u.query if u.query else ''),headers={k:v for k,v in q.headers.items() if k!='cookie'},content=q.post_data_buffer,follow_redirects=False)
                    data=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {'content-length','content-encoding','transfer-encoding','set-cookie'}},body=res.content)
                    if u.path.startswith('/v2-static/') and res.status_code==200:assets[q.url]=data
                    r.fulfill(**data)
                page.route('**/*',respond)
                for width,height in ((320,640),(390,844),(1440,900)):
                    page.set_viewport_size({'width':width,'height':height});page.goto(BASE+'/register')
                    expect(page.locator('html[data-ic-page-boot]')).to_have_count(0)
                    page.locator('#toggle-pw-btn').click();expect(page.locator('.ic-async-indicator')).to_be_hidden();page.locator('#toggle-pw-btn').click()
                    page.locator('input[name=name]').fill('Synthetic Candidate');page.locator('input[name=email]').fill('loader-fixture@example.com');page.locator('input[name=password]').fill(secrets.token_urlsafe(24)+'Aa1!');page.locator('#agree-terms').check()
                    button=page.locator('#connected-register button[type=submit]');button.click()
                    expect(button).to_have_attribute('data-ic-action-busy','true')
                    expect(page.locator('.ic-async-indicator')).to_be_visible(timeout=5000)
                    expect(page.locator('.ic-async-indicator')).to_contain_text('Creating your account')
                    assert page.locator('.ic-async-indicator img').get_attribute('src')=='/v2-static/favicon.svg'
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                    assert page.locator('.ic-async-indicator').evaluate('e=>getComputedStyle(e).pointerEvents==="none"')
                    assert pending;pending.pop(0).fulfill(status=503,content_type='application/json',body='{}')
                    expect(page.locator('.ic-async-indicator')).to_be_hidden();expect(button).not_to_have_attribute('data-ic-action-busy','true');expect(button).to_be_enabled()
                    assert len(page.locator('input[name=password]').input_value())>=12
                print('PASS all three delayed form states',flush=True)
                page.emulate_media(reduced_motion='no-preference');page.set_viewport_size({'width':1440,'height':900});page.goto(BASE+'/')
                page.locator('a[href="/features"]:visible').first.click()
                page.wait_for_url('**/features');expect(page.locator('.ic-async-indicator')).to_be_hidden();expect(page.locator('.ic-global-progress')).to_be_hidden()
                expect(page.locator('html[data-ic-page-boot]')).to_have_count(0)
                assert not errors,errors
                print('PASS 3 responsive branded/action loading states, failure cleanup, no fake progress on instant controls, navigation cleanup.')
            finally:browser.close();app.state.engine.dispose()
if __name__=='__main__':main()
