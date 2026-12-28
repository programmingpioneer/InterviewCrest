"""Exercise the fresh app's CSP in an isolated browser, without restarting the active preview."""
import sys,tempfile
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
from app.connected_web import create_connected_app
from app.db.models import Base, User, Category, utcnow
from app.db.session import build_engine
from app.core.config import Settings
from app.modules.auth.security import hash_password
origin='https://testserver'
with tempfile.TemporaryDirectory() as d:
 db=Path(d)/'browser.sqlite'
 engine=build_engine(Settings('test',origin,'','sqlite:///'+db.as_posix()))
 Base.metadata.create_all(engine);engine.dispose()
 app=create_connected_app(db,origin)
 try:
  with app.state.session_factory.begin() as session:
   session.add_all([User(email='qa@example.com',name='QA',password_hash=hash_password('Synthetic-pass-123'),verified_at=utcnow()),Category(id=1,slug='software-engineering',name='Software Engineer')])
  with TestClient(app,base_url=origin) as c:
   headers={'Origin':origin}
   assert c.post('/api/v1/auth/login',headers=headers,json={'email':'qa@example.com','password':'Synthetic-pass-123'}).status_code==200
   result=c.post('/api/v1/interviews',headers={**headers,'Idempotency-Key':str(uuid4())},json={'category_id':1,'level':'entry','language':'en','topic':'software-engineering/classes-and-objects'})
   assert result.status_code==201;sid=result.json()['id']
   assert c.post(f'/api/v1/interviews/{sid}/start',headers=headers).status_code==200
   for i in (0,2,4):
    assert c.post(f'/api/v1/interviews/{sid}/answers',headers=headers,json={'sequence':i,'answer':'I have no idea'}).status_code==200
   with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge',headless=True)
    page=b.new_page(viewport={'width':1440,'height':900})
    errors=[];csp=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda msg:csp.append(msg.text) if msg.type=='error' and ('Content Security Policy' in msg.text or 'Refused to' in msg.text) else None)
    def route(r):
     req=r.request;u=urlsplit(req.url)
     hdr={k:v for k,v in req.headers.items() if k not in ('host','cookie','content-length')}
     res=c.request(req.method,u.path+('?' + u.query if u.query else ''),headers=hdr,content=req.post_data_buffer,follow_redirects=False)
     response_headers={k:v for k,v in res.headers.items() if k not in ('content-length','transfer-encoding','content-encoding')}
     r.fulfill(status=res.status_code,headers=response_headers,body=res.content)
    page.route(origin+'/**',route)
    page.goto(origin+'/learning-introduction')
    expect(page.locator('#public-nav')).to_be_visible()
    page.locator('a[href="/v2-static/public-tracks/software-engineering.html"]:visible').first.click()
    expect(page).to_have_url(origin+'/v2-static/public-tracks/software-engineering.html')
    page.locator('a[href="/v2-static/public-guides/software-engineering/classes-and-objects.html"]:visible').first.click()
    expect(page.locator('#public-lesson')).to_be_visible()
    page.goto(origin+'/interview/setup')
    expect(page.locator('.role-card').first).to_be_visible()
    page.goto(origin+f'/interview/results/{sid}')
    expect(page.locator('[data-report-score]')).to_have_text('0/100')
    expect(page.locator('.topic-flow-header')).to_be_visible()
    assert not errors,errors
    assert not csp,csp
    print('PASS fresh HTTP security policy: public guide, role setup, topic result and scripts under CSP',flush=True)
    b.close()
 finally:app.state.engine.dispose()
