from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from app.db.models import Base, User, Category, utcnow
from app.db.session import build_engine
from app.core.config import Settings
from app.local_app import create_local_app
from app.modules.auth.service import issue_session

class InterviewSessionsTest(unittest.TestCase):
    def test_create_and_ownership(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"test.sqlite"
            engine=build_engine(Settings("test","https://testserver","","sqlite:///"+path.as_posix()))
            Base.metadata.create_all(engine)
            engine.dispose()
            app=create_local_app(path,"https://testserver")
            try:
                with app.state.session_factory() as db:
                    a=User(email="a@example.com",name="A",password_hash="unused",verified_at=utcnow())
                    b=User(email="b@example.com",name="B",password_hash="unused",verified_at=utcnow())
                    c=Category(slug="software",name="Software")
                    db.add_all([a,b,c]); db.flush()
                    token_a=issue_session(db,a); token_b=issue_session(db,b); cid=c.id
                    db.commit()
                payload={"category_id":cid,"level":"student","language":"en"}
                headers={"Origin":"https://testserver","Idempotency-Key":"a13bfe20-1c22-4f99-8b35-29ad12b2ac77"}
                with TestClient(app,base_url="https://testserver") as client:
                    url="/api/v1/interviews"
                    self.assertEqual(client.post(url,json=payload,headers=headers).status_code,401)
                    client.cookies.set("ic_session",token_a)
                    self.assertEqual(client.get(url+"/categories").json()[0]["id"],cid)
                    self.assertEqual(client.post(url,json=payload).status_code,403)
                    self.assertEqual(client.post(url,json={**payload,"user_id":999},headers=headers).status_code,422)
                    self.assertEqual(client.post(url,json={**payload,"category_id":999},headers=headers).status_code,404)
                    result=client.post(url,json=payload,headers=headers)
                    self.assertEqual(result.status_code,201)
                    session=result.json()
                    self.assertEqual(client.post(url,json=payload,headers=headers).json(),session)
                    self.assertEqual(client.post(url,json={**payload,"level":"senior"},headers=headers).status_code,409)
                    self.assertEqual(len(client.get(url).json()),1)
                    self.assertEqual(session["status"],"created")
                    self.assertEqual(client.get(url+"/"+str(session["id"])).json(),session)
                    endpoint=url+"/"+str(session["id"])
                    self.assertEqual(client.post(endpoint+"/answers",json={"sequence":0,"answer":"test"},headers=headers).status_code,409)
                    self.assertEqual(client.post(endpoint+"/start",headers=headers).status_code,200)
                    self.assertEqual(client.post(endpoint+"/start",headers=headers).status_code,200)
                    self.assertEqual(client.post(endpoint+"/answers",json={"sequence":0,"answer":"   "},headers=headers).status_code,422)
                    barrier=Barrier(2)
                    def concurrent_answer(value):
                        with TestClient(app,base_url="https://testserver") as peer:
                            peer.cookies.set("ic_session",token_a)
                            barrier.wait(timeout=10)
                            return peer.post(endpoint+"/answers",json={"sequence":0,"answer":value},headers=headers).status_code
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        codes=list(pool.map(concurrent_answer,["Example answer","Other answer"]))
                    self.assertEqual(sorted(codes),[200,409])
                    saved=client.get(endpoint+"/turns").json()["turns"]
                    self.assertEqual(len(saved),3)
                    self.assertEqual(client.get(url).json()[0]["id"],session["id"])
                    for seq in (2,4):
                        response=client.post(endpoint+"/answers",json={"sequence":seq,"answer":"Example answer"},headers=headers)
                        self.assertEqual(response.status_code,200)
                        replay=client.post(endpoint+"/answers",json={"sequence":seq,"answer":"Example answer"},headers=headers)
                        self.assertEqual(replay.json(),response.json())
                        self.assertEqual(client.post(endpoint+"/answers",json={"sequence":seq,"answer":"duplicate"},headers=headers).status_code,409)
                    self.assertEqual(response.json()["status"],"submitted")
                    self.assertEqual(len(client.get(endpoint+"/turns").json()["turns"]),6)
                    for _ in range(9):
                        fresh={**headers,"Idempotency-Key":str(uuid4())}
                        self.assertEqual(client.post(url,json=payload,headers=fresh).status_code,201)
                    self.assertEqual(client.post(url,json=payload,headers={**headers,"Idempotency-Key":str(uuid4())}).status_code,429)
                    self.assertEqual(client.post(url,json=payload,headers=headers).status_code,201)
                    client.cookies.set("ic_session",token_b)
                    self.assertEqual(client.get(url).json(),[])
                    self.assertEqual(client.get(endpoint+"/turns").status_code,404)
                    self.assertEqual(client.post(endpoint+"/answers",json={"sequence":0,"answer":"other"},headers=headers).status_code,404)
                    self.assertEqual(client.get(url+"/"+str(session["id"])).status_code,404)
            finally:
                app.state.engine.dispose()
