"""Reproduce the inactive initial OTP page and successful-signup password flash.
Uses a disposable staging product, synthetic addresses and mock delivery only.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import secrets
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect
from sqlalchemy import create_engine,select,func
from app.db.models import Base, MailOutboxJob, User
from app.db.session import build_session_factory
from app.modules.auth.mail_worker import drain_one
from app.staging_product import build_staging_product
from scripts.qa_otp_resend import Mailer

BASE="https://testserver"
ALLOWED="approved-fixture@example.com"
OUTSIDE="outside-fixture@example.com"
SECOND="initial-failure-fixture@example.com"


def main():
    with TemporaryDirectory(prefix="ic-initial-otp-",ignore_cleanup_errors=True) as folder:
        engine=create_engine("sqlite:///"+(Path(folder)/"test.sqlite").as_posix());Base.metadata.create_all(engine)
        factory=build_session_factory(engine);secret=secrets.token_bytes(32);mailer=Mailer()
        app=build_staging_product(factory,secret,BASE,mailer,[ALLOWED,SECOND],google_provider=object(),guest_agents=None)
        try:
            with TestClient(app,base_url=BASE) as client,sync_playwright() as pw:
                browser=pw.chromium.launch(channel="msedge",headless=True)
                ctx=browser.new_context(viewport={"width":390,"height":844},reduced_motion="reduce")
                assets={};checks={"delivery":0};errors=[]
                def route(r):
                    q=r.request;u=urlsplit(q.url)
                    if u.hostname!="testserver":return r.abort()
                    if u.path.startswith("/v2-static/") and q.url in assets:return r.fulfill(**assets[q.url])
                    if u.path=="/api/v1/auth/verification-delivery":
                        import json
                        payload=json.loads(q.post_data_buffer or b"{}")
                        if payload.get("email")==ALLOWED:
                            checks["delivery"]+=1
                            if checks["delivery"]>=2:drain_one(factory,secret,mailer)
                        elif payload.get("email")==SECOND:
                            drain_one(factory,secret,mailer)
                    res=client.request(q.method,u.path+("?"+u.query if u.query else ""),headers={k:v for k,v in q.headers.items() if k!="cookie"},content=q.post_data_buffer,follow_redirects=False)
                    payload=dict(status=res.status_code,headers={k:v for k,v in res.headers.items() if k not in {"content-length","content-encoding","transfer-encoding","set-cookie"}},body=res.content)
                    if u.path.startswith("/v2-static/") and res.status_code==200:assets[q.url]=payload
                    r.fulfill(**payload)
                ctx.route("**/*",route);p=ctx.new_page();p.on("pageerror",lambda e:errors.append(type(e).__name__))
                p.add_init_script("try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}")
                p.goto(BASE+"/register")
                def fill(email):
                    p.locator('input[name=name]').fill('Synthetic Candidate');p.locator('input[name=email]').fill(email);p.locator('input[name=password]').fill(secrets.token_urlsafe(24)+"Aa1!");p.locator('#agree-terms').check()
                def submit():p.locator('#connected-register button[type=submit]').click()
                fill(OUTSIDE);p.locator('input[name=password]').fill('short');submit()
                expect(p.locator('#pw-error')).to_be_visible();expect(p).to_have_url(BASE+'/register')
                fill(OUTSIDE);submit()
                expect(p.locator('#register-status')).to_contain_text('could not start email verification',timeout=8000,ignore_case=True)
                expect(p).to_have_url(BASE+'/register');expect(p.locator('#pw-error')).to_be_hidden()
                assert len(p.locator('input[name=password]').input_value())>=12
                with factory() as db:assert db.scalar(select(func.count()).select_from(MailOutboxJob))==0 and db.scalar(select(func.count()).select_from(User))==0
                assert not mailer.sent
                print('PASS inactive/blocked registration does not show OTP or false password error',flush=True)
                fill(ALLOWED)
                p.evaluate("""()=>{sessionStorage.setItem('qa:password-flash','false');const field=document.getElementById('pw-error');new MutationObserver(()=>{if(!field.hidden)sessionStorage.setItem('qa:password-flash','true')}).observe(field,{attributes:true,attributeFilter:['hidden']});}""")
                submit();p.wait_for_url('**/verify-email*')
                expect(p.locator('#verify-status')).to_contain_text('sent',timeout=16000,ignore_case=True)
                assert checks['delivery']>=2 and len(mailer.sent)==1
                assert p.evaluate("sessionStorage.getItem('qa:password-flash')")=="false"
                print('PASS first queued OTP is checked until provider acceptance; no password flash',flush=True)
                # A replacement registration makes the previous handle stale, even within the visible timer.
                fresh=client.post('/api/v1/auth/register',headers={'Origin':BASE},json={'name':'Synthetic Candidate','email':ALLOWED,'password':secrets.token_urlsafe(24)+"Aa1!"});assert fresh.status_code==202
                p.locator('#otp-resend').click()
                expect(p.locator('#otp-no-challenge')).to_be_visible();expect(p.locator('#panel-otp')).to_be_hidden()
                expect(p.locator('#otp-gate-message')).to_contain_text('no longer active',ignore_case=True)
                assert p.evaluate("sessionStorage.getItem('ic_verification')===null")
                print('PASS stale resend clears unusable challenge and timer with clear recovery',flush=True)
                # Fail the replacement fixture and a newly issued initial email; a terminal
                # provider failure is recoverable with a valid handle and a new code.
                mailer.fail=True;drain_one(factory,secret,mailer)
                p.goto(BASE+'/register');fill(SECOND);submit();p.wait_for_url('**/verify-email*')
                expect(p.locator('#verify-status')).to_contain_text('could not be sent',timeout=16000,ignore_case=True)
                expect(p.locator('#otp-resend')).to_be_enabled()
                assert len(mailer.sent)==1
                mailer.fail=False;p.locator('#otp-resend').click()
                expect(p.locator('#verify-status')).to_contain_text('sent',timeout=16000,ignore_case=True)
                assert len(mailer.sent)==2 and mailer.sent[-1][1]==SECOND
                p.locator('#otp-1').fill(mailer.sent[-1][2]);p.locator('#verify-submit-btn').click();p.wait_for_url('**/login*')
                print('PASS initial provider failure remains retryable; resent code verifies successfully',flush=True)
                assert not errors,errors
                browser.close()
        finally:engine.dispose()

if __name__=='__main__':main()
