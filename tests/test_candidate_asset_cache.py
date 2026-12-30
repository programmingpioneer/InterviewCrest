import unittest
from tests import test_staging_workspace_media as fixture
class CandidateAssetCacheTest(unittest.TestCase):
    setUp=fixture.WorkspaceMediaTests.setUp

    def test_static_freshness_and_private_boundary(self):
        original_bytes=conditional_bytes=0
        for asset in ("guest.js","stitch-navbar-popover.css","ic-lucide-icons.svg","stitch-auth-material-symbols.woff2","profile-stitch-cover.webp"):
            path="/v2-static/"+asset
            fresh=self.client.get(path+"?v=cache-fixture",headers={"Accept-Encoding":"identity"})
            self.assertEqual(fresh.status_code,200)
            self.assertEqual(fresh.headers.get("cache-control"),"public, max-age=3600, must-revalidate")
            self.assertNotIn("immutable",fresh.headers["cache-control"])
            self.assertIn("etag",fresh.headers)
            unchanged=self.client.get(path+"?v=cache-fixture",headers={"If-None-Match":fresh.headers["etag"],"Accept-Encoding":"identity"})
            self.assertEqual(unchanged.status_code,304)
            original_bytes+=len(fresh.content);conditional_bytes+=len(unchanged.content)
            self.assertEqual(unchanged.content,b"")
            self.assertEqual(unchanged.headers["cache-control"],fresh.headers["cache-control"])
            mutable=self.client.get(path)
            self.assertEqual(mutable.headers["cache-control"],"public, max-age=0, must-revalidate")
        for path in ("/","/login","/register","/verify-email","/settings","/profile/me","/api/v1/auth/navbar","/api/v1/auth/me","/api/v1/health","/api/v1/auth/workspace-image/avatar","/v2-static/studio-preview/index.html"):
            r=self.client.get(path,follow_redirects=False,headers={"If-None-Match":fresh.headers["etag"]})
            self.assertEqual(r.headers.get("cache-control"),"no-store",path)
            self.assertNotEqual(r.status_code,304,path)
        self.assertEqual(self.client.get("/v2-static/studio-preview/index.html").status_code,404)
        print(f"5 static assets: initial {original_bytes} bytes, conditional responses {conditional_bytes} body bytes; explicitly versioned assets fresh for 3600s.")


    def test_gzip_text_assets_are_smaller_and_representation_validators_are_distinct(self):
        raw_bytes=wire_bytes=0
        for asset in ("guest.js","stitch-navbar-popover.css","ic-lucide-icons.svg","stitch-home-exact-tailwind.css"):
            path="/v2-static/"+asset+"?v=perf-fixture"
            identity=self.client.get(path,headers={"Accept-Encoding":"identity"})
            compressed=self.client.get(path,headers={"Accept-Encoding":"gzip"})
            self.assertEqual(compressed.status_code,200)
            self.assertEqual(compressed.content,identity.content)
            self.assertEqual(compressed.headers.get("content-encoding"),"gzip")
            self.assertIn("accept-encoding",compressed.headers["vary"].lower())
            self.assertIn("accept-encoding",identity.headers["vary"].lower())
            self.assertNotEqual(compressed.headers["etag"],identity.headers["etag"])
            self.assertEqual(compressed.headers["cache-control"],identity.headers["cache-control"])
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"gzip","If-None-Match":compressed.headers["etag"]}).status_code,304)
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"gzip","If-None-Match":identity.headers["etag"]}).status_code,200)
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"identity","If-None-Match":compressed.headers["etag"]}).status_code,200)
            raw_bytes+=int(identity.headers["content-length"])
            wire_bytes+=int(compressed.headers["content-length"])
        self.assertLess(wire_bytes,raw_bytes*.5)
        print(f"Text asset transfer: {raw_bytes} -> {wire_bytes} bytes (gzip).")


    def test_compression_respects_range_negotiation_and_private_boundaries(self):
        path="/v2-static/guest.js"
        identity=self.client.get(path,headers={"Accept-Encoding":"gzip;q=0, *;q=1"})
        self.assertNotIn("content-encoding",identity.headers)
        ranged=self.client.get(path,headers={"Accept-Encoding":"gzip","Range":"bytes=0-31"})
        self.assertEqual(ranged.status_code,206)
        self.assertEqual(len(ranged.content),32)
        self.assertNotIn("content-encoding",ranged.headers)
        head=self.client.head(path,headers={"Accept-Encoding":"gzip"})
        self.assertEqual(head.status_code,200)
        self.assertEqual(head.content,b"")
        normal=self.client.get(path,headers={"Accept-Encoding":"gzip"})
        self.assertEqual(head.headers.get("content-encoding"),"gzip")
        self.assertEqual(head.headers["content-length"],normal.headers["content-length"])
        self.assertEqual(head.headers["etag"],normal.headers["etag"])
        for path in ("/", "/login", "/profile/me", "/api/v1/auth/navbar",
                     "/v2-static/studio-preview/index.html", "/v2-static/missing.js",
                     "/v2-static/inter-latin-wght-normal.woff2", "/v2-static/profile-stitch-cover.webp"):
            response=self.client.get(path,headers={"Accept-Encoding":"gzip"},follow_redirects=False)
            self.assertNotIn("content-encoding",response.headers,path)


    def test_shared_exact_fonts_use_content_versioned_cache_urls(self):
        import hashlib
        import re
        from pathlib import Path
        css_path=Path(__file__).resolve().parents[1]/"app"/"static"/"stitch-home-exact-fonts.css"
        fonts=set(re.findall(r"url\(['\"]?([^)'\"]+\.woff2(?:\?v=[a-f0-9]+)?)['\"]?\)",css_path.read_text(encoding="utf-8")))
        self.assertGreaterEqual(len(fonts),4)
        for font in fonts:
            name,separator,digest=font.partition("?v=")
            self.assertTrue(separator,font)
            expected=hashlib.sha256((css_path.parent/name).read_bytes()).hexdigest()[:16]
            self.assertEqual(digest,expected,font)
            self.assertEqual(self.client.get("/v2-static/"+font).headers["cache-control"],"public, max-age=3600, must-revalidate")

    def test_changed_asset_invalidates_compressed_cache(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from app.candidate_static import CandidateStaticFiles
        with TemporaryDirectory() as tmp:
            asset=Path(tmp)/"sample.js"
            asset.write_bytes(b"// first revision\n"*128)
            app=FastAPI()
            app.mount("/assets",CandidateStaticFiles(directory=tmp))
            with TestClient(app) as client:
                before=client.get("/assets/sample.js",headers={"Accept-Encoding":"gzip"})
                self.assertEqual(before.headers["content-encoding"],"gzip")
                asset.write_bytes(b"// second revision\n"*128)
                after=client.get("/assets/sample.js",headers={"Accept-Encoding":"gzip","If-None-Match":before.headers["etag"]})
                self.assertEqual(after.status_code,200)
                self.assertNotEqual(after.headers["etag"],before.headers["etag"])
                self.assertEqual(after.content,asset.read_bytes())

    def test_pinned_camera_assets_are_cacheable_without_expanding_private_cache(self):
        for name in ("vision_bundle.mjs","wasm/vision_wasm_internal.wasm","wasm/vision_wasm_nosimd_internal.wasm","face_landmarker.task","selfie_segmenter.tflite","pose_landmarker_lite.task"):
            with self.subTest(asset=name):
                r=self.client.head("/v2-static/mediapipe-0.10.32/"+name)
                self.assertEqual(r.status_code,200)
                self.assertEqual(r.headers["cache-control"],"public, max-age=86400, must-revalidate")
                self.assertEqual(r.content,b"")
                if name.endswith(".wasm"):self.assertEqual(r.headers["content-type"],"application/wasm")
                if name.endswith(".mjs"):self.assertIn("javascript",r.headers["content-type"])
        for asset in ("ASSETS.json","PROVENANCE.txt"):
            r=self.client.get("/v2-static/mediapipe-0.10.32/"+asset)
            self.assertEqual(r.headers["cache-control"],"no-store")
        missing=self.client.get('/v2-static/mediapipe-0.10.32/missing.task')
        self.assertEqual(missing.status_code,404)
        self.assertFalse(missing.headers.get('cache-control','').startswith('public'))

    def test_camera_worker_csp_only_allows_local_models(self):
        worker=self.client.get("/v2-static/face-detector/worker.js?v=mp1")
        self.assertEqual(worker.status_code,200)
        self.assertIn("connect-src 'self'",worker.headers["content-security-policy"])
        self.assertIn("'wasm-unsafe-eval'",worker.headers["content-security-policy"])
        self.assertNotIn("'unsafe-eval'",worker.headers["content-security-policy"])
        home=self.client.get("/")
        self.assertNotIn("wasm-unsafe-eval",home.headers["content-security-policy"])

    def test_camera_wasm_uses_bounded_precompressed_representation(self):
        for name in ("vision_wasm_internal.wasm","vision_wasm_nosimd_internal.wasm"):
            path="/v2-static/mediapipe-0.10.32/wasm/"+name
            raw=self.client.get(path,headers={"Accept-Encoding":"identity"})
            compressed=self.client.get(path,headers={"Accept-Encoding":"gzip"})
            self.assertEqual(raw.content,compressed.content)
            self.assertEqual(compressed.headers.get("content-encoding"),"gzip")
            self.assertLess(int(compressed.headers["content-length"]),int(raw.headers["content-length"])*.35)
            self.assertNotEqual(compressed.headers["etag"],raw.headers["etag"])
            self.assertIn("accept-encoding",raw.headers["vary"].lower())
            self.assertIn("accept-encoding",compressed.headers["vary"].lower())
            self.assertEqual(self.client.head(path,headers={"Accept-Encoding":"gzip"}).headers["etag"],compressed.headers["etag"])
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"gzip","If-None-Match":compressed.headers["etag"]}).status_code,304)
            self.assertEqual(self.client.get(path,headers={"Accept-Encoding":"identity","If-None-Match":compressed.headers["etag"]}).status_code,200)
            ranged=self.client.get(path,headers={"Accept-Encoding":"gzip","Range":"bytes=0-31"})
            self.assertEqual(ranged.status_code,206)
            self.assertEqual(ranged.content,raw.content[:32])
            self.assertNotIn("content-encoding",ranged.headers)

    def test_avatar_assets_local_without_page_wasm_or_duplicate_audio(self):
        import json,struct
        for name in ("male","female"):
            path="/v2-static/avatar3d-v1/"+name+".glb"
            r=self.client.get(path,headers={"Accept-Encoding":"gzip"})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers.get("content-type"),"model/gltf-binary")
            self.assertEqual(r.headers.get("content-encoding"),"gzip")
            self.assertEqual(r.content[:4],b"glTF")
            g=json.loads(r.content[20:20+struct.unpack_from("<I",r.content,12)[0]])
            self.assertNotIn("EXT_meshopt_compression",g.get("extensionsRequired",[]))
            targets={n for mesh in g["meshes"] for n in mesh.get("extras",{}).get("targetNames",[])}
            self.assertIn("viseme_aa",targets)
            self.assertIn("eyeBlinkLeft",targets)
        for path in ("/guest/setup","/"):
            r=self.client.get(path)
            self.assertNotIn("wasm-unsafe-eval",r.headers["content-security-policy"])

    def test_female_hijab_is_a_local_versioned_avatar_asset(self):
        response=self.client.get("/v2-static/avatar3d-v1/female-hijab.mjs?v=ensemble-1")
        self.assertEqual(response.status_code,200)
        self.assertIn("javascript",response.headers["content-type"])
        self.assertEqual(response.headers["cache-control"],"public, max-age=86400, must-revalidate")
        self.assertNotIn("wasm-unsafe-eval",response.headers.get("content-security-policy",""))

    def test_selected_ensemble_is_bounded_local_and_credited(self):
        import json,struct
        path="/v2-static/avatar3d-v1/ensemble-scarf.glb"
        r=self.client.get(path,headers={"Accept-Encoding":"gzip"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers["content-type"],"model/gltf-binary")
        self.assertEqual(r.headers["content-encoding"],"gzip")
        self.assertLess(len(r.content),512*1024)
        g=json.loads(r.content[20:20+struct.unpack_from("<I",r.content,12)[0]])
        self.assertEqual(g["asset"]["extras"]["title"],"Full Clothes Hijab Ensemble")
        self.assertIn("CC-BY-4.0",g["asset"]["extras"]["license"])
        self.assertTrue(all("uri" not in x for x in g["images"]+g["buffers"]))
        help=self.client.get("/help").text
        self.assertIn("Full Clothes Hijab Ensemble",help)
        self.assertIn("creativecommons.org/licenses/by/4.0",help)

    def test_local_skin_detail_module_is_versioned_and_bounded(self):
        response=self.client.get("/v2-static/avatar3d-v1/studio-skin.mjs?v=1")
        self.assertEqual(response.status_code,200)
        self.assertIn("javascript",response.headers["content-type"])
        self.assertLess(len(response.content),12*1024)
        self.assertEqual(response.headers["cache-control"],"public, max-age=86400, must-revalidate")
    def test_optional_audio_classification_assets_are_local_and_worker_csp_is_narrow(self):
        r=self.client.get("/v2-static/ambient-audio/worker.js")
        self.assertEqual(r.status_code,200)
        self.assertIn("wasm-unsafe-eval",r.headers["content-security-policy"])
        self.assertIn("connect-src 'self'",r.headers["content-security-policy"])
        model=self.client.get("/v2-static/mediapipe-audio-0.10.32/yamnet.tflite")
        self.assertEqual(model.status_code,200)
        self.assertEqual(len(model.content),4126810)
        self.assertEqual(model.headers["cache-control"],"public, max-age=86400, must-revalidate")
        setup=self.client.get("/guest/setup")
        self.assertNotIn("wasm-unsafe-eval",setup.headers["content-security-policy"])
        self.assertIn("noise-check",setup.text)

    def test_pinned_avatar_and_vision_asset_integrity(self):
        import hashlib, json
        from pathlib import Path
        static = Path(__file__).resolve().parents[1] / "app" / "static"
        for directory in ("avatar3d-v1", "mediapipe-0.10.32", "mediapipe-audio-0.10.32"):
            base = static / directory
            manifest = json.loads((base / "ASSETS.json").read_text(encoding="utf-8"))
            for name, descriptor in manifest.items():
                with self.subTest(directory=directory, asset=name):
                    content = (base / name).read_bytes()
                    self.assertEqual(len(content), descriptor["bytes"])
                    self.assertEqual(hashlib.sha256(content).hexdigest(), descriptor["sha256"])
