"""Actual signup/OTP resend QA; disposable database and fake mail."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import re
import secrets
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect
from sqlalchemy import create_engine
from app.db.models import Base, Category
from app.db.session import build_session_factory
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES
from app.modules.auth.mail_worker import drain_one
from app.staging_product import build_staging_product

BASE = "https://testserver"
EMAIL = "otp-fixture@example.com"

class Mailer:
    def __init__(self):
        self.sent = []
        self.fail = False

    def send(self, purpose, recipient, value, job_id):
        if self.fail:
            raise RuntimeError("Synthetic refusal")
        self.sent.append((purpose, recipient, value))
        return "fixture-" + job_id

def main():
    with TemporaryDirectory(prefix="ic-resend-") as temp:
        engine = create_engine("sqlite:///" + (Path(temp) / "test.sqlite").as_posix())
        Base.metadata.create_all(engine)
        factory = build_session_factory(engine)
        with factory.begin() as db:
            db.add_all(Category(slug=k, name=v) for k,v in GUEST_ROLE_NAMES.items())
        mailer = Mailer()
        secret = secrets.token_bytes(32)
        app = build_staging_product(factory, secret, BASE, mailer, [EMAIL],
            google_provider=object(), guest_agents=None)
        try:
            with TestClient(app, base_url=BASE) as client, sync_playwright() as pw:
                browser = pw.chromium.launch(channel="msedge", headless=True)
                context = browser.new_context(viewport={"width":390, "height":844}, reduced_motion="reduce")
                context.add_init_script("""try{localStorage.setItem('ic:cookie-consent:v1',JSON.stringify({version:1,choice:'essential',expires:Date.now()+86400000}))}catch{}""")
                assets = {}
                def serve(route):
                    q = route.request
                    u = urlsplit(q.url)
                    if u.hostname != "testserver":
                        route.abort()
                        return
                    if u.path.startswith("/v2-static/") and q.url in assets:
                        route.fulfill(**assets[q.url])
                        return
                    if u.path == "/api/v1/auth/verification-delivery":
                        drain_one(factory, secret, mailer)
                    res = client.request(q.method,u.path+("?" + u.query if u.query else ""),headers=q.headers,
                        content=q.post_data_buffer, follow_redirects=False)
                    payload = dict(status=res.status_code, headers={k:v for k,v in res.headers.items()
                         if k not in {"content-length","content-encoding","transfer-encoding","set-cookie"}},body=res.content)
                    if u.path.startswith("/v2-static/") and res.status_code == 200:
                        assets[q.url] = payload
                    route.fulfill(**payload)
                context.route("**/*", serve)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda e:errors.append(str(e)))
                page.goto(BASE + "/register")
                page.wait_for_function("!document.documentElement.hasAttribute('data-ic-page-boot')")
                page.locator("input[name=name]").fill("Fixture Candidate")
                page.locator("input[name=email]").fill(EMAIL)
                page.locator("input[name=password]").fill("Fixture-" + secrets.token_urlsafe(18))
                page.locator("#agree-terms").check()
                page.locator("#connected-register button[type=submit]").click()
                page.wait_for_url(BASE + "/verify-email")
                expect(page.locator("#panel-otp")).to_be_visible()
                # Initial signup now confirms delivery; the route may already have drained it.
                if not mailer.sent:assert drain_one(factory, secret, mailer)
                assert len(mailer.sent) == 1
                expect(page.locator("#verify-status")).to_contain_text("sent",timeout=15000)
                # Fails on pre-fix anchor which navigates to /register instead.
                resend = page.locator("#panel-otp").get_by_text(re.compile("^(Request a new code|Resend code)$",re.I))
                resend.click()
                expect(page).to_have_url(BASE + "/verify-email", timeout=3000)
                expect(page.locator(".ic-toast-success").first).to_contain_text("Email sent", timeout=15000)
                assert len(mailer.sent) == 2
                expect(page.locator("#otp-target-email")).to_have_text(EMAIL)
                # Recent expired challenges keep their email and same-page resend.
                with factory.begin() as db:
                    from app.db.models import OTPChallenge, utcnow
                    from datetime import timedelta
                    from sqlalchemy import select
                    db.scalar(select(OTPChallenge).order_by(OTPChallenge.id.desc()).limit(1)).expires_at = utcnow()-timedelta(seconds=5)
                page.evaluate("""() => {const pending=JSON.parse(sessionStorage.getItem('ic_verification'));
                    pending.expiresAt=Date.now()-5000; sessionStorage.setItem('ic_verification',JSON.stringify(pending));}""")
                page.reload()
                expect(page.locator("#otp-expired-banner")).to_be_visible()
                expect(page.locator("#verify-submit-btn")).to_be_disabled()
                expect(page.locator("#otp-target-email")).to_have_text(EMAIL)
                mailer.fail = True
                page.locator("#otp-resend").click()
                expect(page.locator("#verify-status")).to_contain_text("could not be sent",timeout=15000)
                expect(page).to_have_url(BASE + "/verify-email")
                expect(page.locator("#otp-resend")).to_be_enabled()
                assert len(mailer.sent) == 2
                mailer.fail = False
                page.set_viewport_size({"width":1366,"height":768})
                page.locator("#otp-resend").click()
                expect(page.locator(".ic-toast-success").first).to_contain_text("Email sent",timeout=15000)
                assert len(mailer.sent) == 3
                expect(page.locator("#otp-resend")).to_be_enabled()
                page.locator("#otp-resend").click()
                expect(page.locator("#verify-status")).to_contain_text("Too many code requests",timeout=8000)
                expect(page).to_have_url(BASE + "/verify-email")
                assert len(mailer.sent) == 3
                page.locator("#otp-1").fill(mailer.sent[-1][2])
                page.locator("#verify-submit-btn").click()
                page.wait_for_url(BASE + "/login")
                assert not errors,errors
                browser.close()
                print("PASS signup, same-page resend, provider-accepted toast, verification/login; mock mail only")
        finally:
            engine.dispose()

if __name__ == "__main__":
    main()
