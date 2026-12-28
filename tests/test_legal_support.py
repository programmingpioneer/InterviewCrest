import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from app.connected_web import create_connected_app
from app.db.models import Base

class LegalSupportTests(unittest.TestCase):
    def test_legal_reference_and_local_ticket(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"legal.sqlite"
            e=create_engine("sqlite:///"+path.as_posix())
            Base.metadata.create_all(e);e.dispose()
            app=create_connected_app(path,"https://testserver")
            try:
                with TestClient(app,base_url="https://testserver") as c:
                    for page in ("/privacy","/terms","/cookies","/contact"):
                        r=c.get(page)
                        self.assertEqual(r.status_code,200)
                        self.assertIn('id="legal-center"',r.text)
                        for section in ("privacy","terms","cookies","contact"):
                            self.assertIn(f'id="{section}"',r.text)
                        self.assertNotIn("amina.tariq@",r.text)
                        self.assertNotIn("support@interviewcrest.io",r.text)
                        self.assertNotIn("Ticket #IC-4821",r.text)
                    endpoint="/api/v1/support/tickets"
                    body={"request_key":uuid4().hex,"name":"Synthetic QA","email":"support-qa@example.com","topic":"device","message":"Synthetic camera troubleshooting question."}
                    h={"Origin":"https://testserver"}
                    self.assertEqual(c.post(endpoint,json=body,headers={"Origin":"https://untrusted.example"}).status_code,403)
                    self.assertEqual(c.post(endpoint,json={**body,"topic":"invalid"},headers=h).status_code,422)
                    result=c.post(endpoint,json=body,headers=h)
                    self.assertEqual(result.status_code,201)
                    data=result.json()
                    self.assertEqual(data["status"],"saved")
                    self.assertNotIn(body["email"],result.text)
                    self.assertNotIn(body["message"],result.text)
                    retry=c.post(endpoint,json=body,headers=h)
                    self.assertEqual(retry.json()["ticket_id"],data["ticket_id"])
                    self.assertEqual(c.post(endpoint,json={**body,"message":"Changed content cannot reuse token."},headers=h).status_code,409)
                    self.assertIn(c.get(endpoint).status_code,(404,405))
                    with app.state.engine.connect() as db:
                        self.assertEqual(db.execute(text("select count(*) from support_requests")).scalar_one(),1)
            finally:app.state.engine.dispose()

    def test_additive_support_migration_guards_requests(self):
        from alembic.config import Config
        from alembic import command
        from sqlalchemy import inspect
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            db_path=Path(folder)/"migration.sqlite"
            url="sqlite:///"+db_path.as_posix()
            cfg=Config(str(Path(__file__).resolve().parents[1]/"alembic.ini"))
            with patch.dict("os.environ",{"IC_ENV":"test","IC_BASE_URL":"http://localhost","IC_DATABASE_URL":url,"IC_DATABASE_CA_FILE":""}):
                command.upgrade(cfg,"0015")
                e=create_engine(url)
                try:
                    with e.begin() as c:
                        c.execute(text("INSERT INTO users(id,name,email,password_hash,role,created_at) VALUES (1,'Existing','existing@example.com','unused','candidate',CURRENT_TIMESTAMP)"))
                    command.upgrade(cfg,"0016")
                    self.assertIn("support_requests",inspect(e).get_table_names())
                    with e.begin() as c:
                        self.assertEqual(c.execute(text("SELECT COUNT(*) FROM users")).scalar_one(),1)
                        c.execute(text("INSERT INTO support_requests(id,request_key,name,email,topic,message,created_at) VALUES ('id','key','QA','qa@example.com','other','Synthetic request',CURRENT_TIMESTAMP)"))
                    with self.assertRaisesRegex(RuntimeError,"Preserve saved support requests"):
                        command.downgrade(cfg,"0015")
                    with e.begin() as c:
                        self.assertEqual(c.execute(text("SELECT COUNT(*) FROM support_requests")).scalar_one(),1)
                        c.execute(text("DELETE FROM support_requests WHERE id='id'"))
                    command.downgrade(cfg,"0015")
                    self.assertNotIn("support_requests",inspect(e).get_table_names())
                finally:e.dispose()
