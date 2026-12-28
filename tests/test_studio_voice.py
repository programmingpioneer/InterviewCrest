import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from app.connected_web import create_connected_app
from app.db.models import Base,Category
from app.integrations.studio_voice import GREETING,CLOSING,VOICES

class FakeVoice:
    def __init__(self):self.requests=[]
    def catalog(self):return list(VOICES.values())
    def synthesize(self,voice,rate,text):
        self.requests.append((voice,rate,text))
        return {"voice":voice,"audio":"test-audio","cues":[[0,0,10],[10,2,100]],"duration_ms":110}

class StudioVoiceTests(unittest.TestCase):
    def test_owned_server_prompt_and_fixed_preview(self):
        with TemporaryDirectory() as t:
            db=Path(t)/"voice.sqlite"
            engine=create_engine("sqlite:///"+db.as_posix());Base.metadata.create_all(engine);engine.dispose()
            origin="https://testserver";headers={"Origin":origin}
            app=create_connected_app(db,origin);app.state.guest_agents=None
            try:
                with app.state.session_factory.begin() as session:session.add(Category(id=1,slug="software-engineering",name="Software Engineer"))
                with TestClient(app,base_url=origin) as client:
                    self.assertEqual(client.get("/api/v1/studio-voices").json(),{"voices":[]})
                    self.assertEqual(client.post("/api/v1/studio-voice/preview",headers=headers,json={"voice":"studio:alex"}).status_code,503)
                    fake=FakeVoice();app.state.studio_voice_provider=fake
                    self.assertEqual([(v["name"],v["gender"]) for v in client.get("/api/v1/studio-voices").json()["voices"]],[("David","Male"),("Zira","Female")])
                    self.assertEqual(client.post("/api/v1/studio-voice/preview",headers=headers,json={"voice":"studio:maya","text":"arbitrary"}).status_code,422)
                    self.assertEqual(client.post("/api/v1/studio-voice/preview",headers={"Origin":"https://evil.example"},json={"voice":"studio:maya"}).status_code,403)
                    self.assertEqual(client.post("/api/v1/studio-voice/preview",headers=headers,json={"voice":"studio:maya","rate":"1"}).status_code,200)
                    self.assertEqual(fake.requests[-1],("studio:maya","1",GREETING))
                    client.get("/guest/setup")
                    res=client.post("/api/v1/guest-interviews",headers=headers,json={"attempt":str(uuid4()),"role":1,"level":"entry","focus":"balanced","article":"","live":False,"duration_seconds":60})
                    self.assertEqual(res.status_code,201,res.text)
                    api="/api/v1/guest-interviews/"+res.json()["url"].rsplit("/",1)[-1]
                    client.post(api+"/begin",headers=headers,json={})
                    current=client.get(api).json()
                    payload={"voice":"studio:alex","index":0,"lead":False}
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"index":1}).status_code,409)
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"closing":True}).status_code,409)
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"text":"arbitrary"}).status_code,422)
                    self.assertEqual(client.post(api+"/voice",headers=headers,json=payload).status_code,200)
                    self.assertEqual(fake.requests[-1][2],current["question"])
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"lead":True}).status_code,200)
                    self.assertIn("I'm David,",fake.requests[-1][2])
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"voice":"studio:maya","lead":True}).status_code,200)
                    self.assertIn("I'm Zira,",fake.requests[-1][2])
                    with TestClient(app,base_url=origin) as other:
                        self.assertIn(other.post(api+"/voice",headers=headers,json=payload).status_code,(403,404))
                    # Closing audio is available only for a completed, answered interview.
                    # Empty cancellation now discards the session rather than producing a report.
                    answer=client.post(api+"/answer",headers=headers,json={"index":0,"text":"I checked the records and validated the result.","capture":"voice"})
                    self.assertEqual(answer.status_code,200,answer.text)
                    client.post(api+"/finish",headers=headers,json={})
                    finished=client.get(api).json()
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"index":finished["answered"]}).status_code,409)
                    self.assertEqual(client.post(api+"/voice",headers=headers,json={**payload,"index":finished["answered"],"closing":True}).status_code,200)
                    self.assertEqual(fake.requests[-1][2],CLOSING)
            finally:app.state.engine.dispose()
