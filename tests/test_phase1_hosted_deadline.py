"""Phase 1 groundwork: only a trusted server-created transcript gets new timing."""
from datetime import timedelta
from uuid import uuid4
from app.db.models import GuestInterview, utcnow
from app.modules.interviews import guest
from tests import test_phase1_contract
from tests import test_guest_security_readiness as fx


import unittest

class HostedDeadlineTests(unittest.TestCase):
    setUp = test_phase1_contract.PhaseOneContract.setUp
    open = test_phase1_contract.PhaseOneContract.open
    def _seed(self, transcription_seconds=10, transcript_age=1):
        sid = self.open(True)
        path = fx.API + "/" + sid
        self.client.post(path + "/begin", json={}, headers=fx.WRITE)
        self.client.post(path + "/turn-start", json={"index":0}, headers=fx.WRITE)
        now = utcnow()
        created = now - timedelta(seconds=transcript_age)
        stopped = created - timedelta(seconds=transcription_seconds)
        transcript_id = uuid4().hex
        with self.factory.begin() as db:
            item = db.get(GuestInterview, sid)
            state = guest.state_of(item)
            state["turn_started_at"] = (stopped - timedelta(seconds=20)).isoformat()
            state["turn_deadline"] = stopped.isoformat()
            state["voice"] = {"consent":{"granted":True}}
            state["pending_transcript"] = {"id":transcript_id, "index":0,
                "text":"I verified the condition of each artifact.",
                "recording_stopped_at":stopped.isoformat(),
                "created_at":created.isoformat(),
                "expires_at":(now+timedelta(minutes=10)).isoformat()}
            item.state = guest.encoded(state)
            item.revision += 1
        return sid, path, transcript_id

    def _submit(self,path,tid=None):
        payload={"index":0,"text":"Client text must not override confirmed transcript.","capture":"voice"}
        if tid:payload["pending_transcript_id"]=tid
        return self.client.post(path+"/answer",json=payload,headers=fx.WRITE)

    def test_browser_expired_deadline_still_rejected(self):
        _,path,_=self._seed()
        self.assertEqual(self._submit(path).status_code,409)

    def test_hosted_transcription_ten_seconds_uses_server_text(self):
        sid,path,tid=self._seed()
        response=self._submit(path,tid)
        self.assertEqual(response.status_code,200,response.text)
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
            self.assertEqual(state["answers"][0]["text"],"I verified the condition of each artifact.")
            self.assertNotIn("pending_transcript",state)

    def test_hosted_transcription_over_grace_fails_without_saving(self):
        sid,path,tid=self._seed(transcription_seconds=16)
        response=self._submit(path,tid)
        self.assertEqual(response.status_code,409,response.text)
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
            self.assertFalse(state["answers"])
            self.assertIn("pending_transcript",state)

    def test_late_hosted_answer_preserves_pending_transcript(self):
        sid,path,tid=self._seed(transcript_age=6)
        response=self._submit(path,tid)
        self.assertEqual(response.status_code,409,response.text)
        with self.factory() as db:
            state=guest.state_of(db.get(GuestInterview,sid))
            self.assertFalse(state["answers"])
            self.assertIn("pending_transcript",state)
