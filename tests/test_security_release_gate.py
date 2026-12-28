"""Local defensive release gate regressions; disposable database only."""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from app.main import create_app
from app.connected_web import create_connected_app
from app.db.models import Base

class ReleaseGateTests(unittest.TestCase):
    def test_foundation_factory_rejects_production_and_unknown_environment(self):
        for env in ('production','staging','typo'):
            with self.subTest(env=env),patch.dict(os.environ,{'IC_ENV':env}):
                with self.assertRaisesRegex(ValueError,'release HOLD'):
                    create_app()
    def test_render_cannot_accidentally_boot_development_defaults(self):
        with patch.dict(os.environ,{"RENDER":"true","IC_ENV":"development"}):
            with self.assertRaisesRegex(ValueError,"release HOLD"):create_app()
    def test_guest_launcher_rejects_before_creating_or_reusing_preview_db(self):
        from scripts import launch_guest_preview
        with patch.dict(os.environ,{'IC_ENV':'production'}),patch('sys.argv',['launch_guest_preview']),patch('scripts.launch_guest_preview.create_engine') as engine,patch('scripts.launch_guest_preview.TemporaryDirectory') as temp:
            with self.assertRaisesRegex(ValueError,'release HOLD'):launch_guest_preview.main()
            engine.assert_not_called();temp.assert_not_called()
    def test_guest_product_hides_dev_assets_and_docs_but_keeps_public_files(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup)
        p=Path(d.name)/'isolated.sqlite';engine=create_engine('sqlite:///'+p.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(p,'https://testserver');self.addCleanup(app.state.engine.dispose)
        with TestClient(app,base_url='https://testserver') as c:
            for path in ['/v2-static/studio-preview/developer.html','/v2-static/studio-preview/ai-configuration.html','/v2-static/studio-preview/studio.js','/v2-static/STUDIO-PREVIEW/developer.html','/v2-static/%73tudio-preview/developer.html','/docs','/redoc','/openapi.json']:
                with self.subTest(path=path):
                    r=c.get(path);self.assertEqual(r.status_code,404);self.assertEqual(r.headers.get('cache-control'),'no-store')
            for path in ['/','/guest/setup','/v2-static/favicon.svg','/v2-static/stitch-live.js','/v2-static/voice-gallery/am_michael.mp3']:
                self.assertEqual(c.get(path).status_code,200,path)
    def test_explicit_local_developer_fixture_keeps_design_preview(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup)
        p=Path(d.name)/'design.sqlite';engine=create_engine('sqlite:///'+p.as_posix());Base.metadata.create_all(engine);engine.dispose()
        app=create_connected_app(p,'https://testserver',enable_adaptive_fixture=True);self.addCleanup(app.state.engine.dispose)
        with TestClient(app,base_url='https://testserver') as c:
            self.assertEqual(c.get('/v2-static/studio-preview/developer.html').status_code,200)
            self.assertEqual(c.get('/docs').status_code,200)
if __name__=='__main__':unittest.main()
