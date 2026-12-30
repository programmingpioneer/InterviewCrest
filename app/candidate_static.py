"""Static candidate assets; never include developer Studio exports."""
from pathlib import Path
from functools import lru_cache
import gzip
import hashlib
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import FileResponse, Response
from starlette.staticfiles import NotModifiedResponse
import re
from urllib.parse import parse_qsl
from fastapi.staticfiles import StaticFiles
ROOT=Path(__file__).resolve().parent
TEXT_ASSETS={".css",".js",".svg"}
# Exact, version-pinned public ML assets; keep user media and unknown files out.
CAMERA_MODEL_ASSETS={"mediapipe-0.10.32/"+f for f in (
    "vision_bundle.mjs","wasm/vision_wasm_internal.js","wasm/vision_wasm_internal.wasm",
    "wasm/vision_wasm_nosimd_internal.js","wasm/vision_wasm_nosimd_internal.wasm",
    "face_landmarker.task","selfie_segmenter.tflite","pose_landmarker_lite.task")}

AVATAR_MODEL_ASSETS={"avatar3d-v1/"+p for p in (
    "male.glb","female.glb","ensemble-scarf.glb","three/three.module.min.js","three/three.core.min.js",
    "three/addons/loaders/GLTFLoader.js","three/addons/utils/BufferGeometryUtils.js",
    "headaudio.min.mjs","headworklet.min.mjs","interviewer.mjs","speech-motion.mjs","studio-skin.mjs","female-hijab.mjs","model-en-mixed.bin")}
AUDIO_MODEL_ASSETS={"mediapipe-audio-0.10.32/"+f for f in (
    "audio_bundle.mjs","wasm/audio_wasm_internal.js","wasm/audio_wasm_internal.wasm",
    "wasm/audio_wasm_nosimd_internal.js","wasm/audio_wasm_nosimd_internal.wasm","yamnet.tflite")}
PUBLIC_MODEL_ASSETS=CAMERA_MODEL_ASSETS|AVATAR_MODEL_ASSETS|AUDIO_MODEL_ASSETS
PRECOMPRESSED_MODEL_ASSETS={p for p in PUBLIC_MODEL_ASSETS if p.endswith(('.wasm','.glb'))}

GZIP_MAX=256*1024


def accepts_gzip(headers):
    """Explicit gzip refusal wins over a wildcard; malformed q-values fail closed."""
    qualities={}
    for entry in ",".join(headers.getlist("accept-encoding")).lower().split(","):
        coding,*params=entry.split(";")
        coding=coding.strip()
        if not coding:
            continue
        quality=1.0 if len(params)<=1 else 0.0
        if len(params)>1:
            params=[]
        for param in params:
            match=re.fullmatch(r"q\s*=\s*(0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)",param.strip())
            if not match:
                quality=0.0
                break
            quality=float(match.group(1))
        qualities[coding]=min(qualities.get(coding,1.0),quality)
    return qualities.get("gzip",qualities.get("*",0.0))>0


@lru_cache(maxsize=24)
def compressed_asset(path,mtime_ns,size,inode):
    """Bounded process cache, keyed by the actual file revision."""
    try:
        with open(path,"rb") as source:
            raw=source.read(GZIP_MAX+1)
        stat=Path(path).stat()
    except OSError:
        return None
    if len(raw)!=size or not 1024<=len(raw)<=GZIP_MAX or (stat.st_mtime_ns,stat.st_size,stat.st_ino)!=(mtime_ns,size,inode):
        return None
    compressed=gzip.compress(raw,compresslevel=5,mtime=0)
    if len(compressed)>=len(raw):
        return None
    return compressed,'"'+hashlib.sha256(compressed).hexdigest()+'"'


class CandidateStaticFiles(StaticFiles):
    """Development-only Studio exports are not candidate-facing assets."""
    def lookup_path(self,path):
        full,stat=super().lookup_path(path)
        if stat is not None and Path(full).resolve().is_relative_to((ROOT/"static"/"studio-preview").resolve()):
            return "",None
        return full,stat



    async def get_response(self,path,scope):
        suffix=Path(path).suffix.lower()
        request_headers=Headers(scope=scope)
        normalized=path.replace("\\","/")
        precompressed=normalized in PRECOMPRESSED_MODEL_ASSETS
        # Serve deterministic, precompressed models/runtime only on exact pinned URLs.
        # Preserve identity/ranges and representation-specific conditional validators.
        if precompressed and scope.get("method") in {"GET","HEAD"} and accepts_gzip(request_headers) and not request_headers.get("range") and not request_headers.get("if-range"):
            _,stat=self.lookup_path(path+".gz")
            if stat is not None:
                response=await super().get_response(path+".gz",scope)
                if response.status_code in {200,304}:
                    response.headers["Content-Encoding"]="gzip"
                    if response.status_code==200:response.headers["Content-Type"]="application/wasm" if suffix==".wasm" else "model/gltf-binary"
                    response.headers["Cache-Control"]="public, max-age=86400, must-revalidate"
                    response.headers.add_vary_header("Accept-Encoding")
                    return response
        negotiate=suffix in TEXT_ASSETS and scope.get("method") in {"GET","HEAD"}
        encoded=negotiate and accepts_gzip(request_headers) and not request_headers.get("range") and not request_headers.get("if-range")
        if encoded:
            # Compare conditional validators against the selected representation,
            # not the identity file ETag assigned by the base implementation.
            lookup_scope={**scope,"headers":[(k,v) for k,v in scope["headers"] if k.lower() not in {b"if-none-match",b"if-modified-since"}]}
            response=await super().get_response(path,lookup_scope)
            result=None
            if isinstance(response,FileResponse) and response.status_code==200 and response.stat_result is not None:
                stat=response.stat_result
                if 1024<=stat.st_size<=GZIP_MAX:
                    result=await run_in_threadpool(compressed_asset,str(response.path),stat.st_mtime_ns,stat.st_size,stat.st_ino)
            if result:
                body,etag=result
                headers=dict(response.headers)
                headers.pop("accept-ranges",None)
                headers.update({"content-encoding":"gzip","content-length":str(len(body)),"etag":etag})
                response=Response(body if scope["method"]=="GET" else b"",headers=headers)
                if self.is_not_modified(response.headers,request_headers):
                    response=NotModifiedResponse(response.headers)
            else:
                response=await super().get_response(path,scope)
        else:
            response=await super().get_response(path,scope)
        if (negotiate or precompressed) and response.status_code in {200,206,304}:
            response.headers.add_vary_header("Accept-Encoding")
        # Cache only repository-owned static presentation assets; never HTML,
        # JSON, text, developer exports, API records or error responses.
        if path.replace("\\","/") in {"face-detector/worker.js","ambient-audio/worker.js"} and response.status_code in {200,206,304}:
            # Only this dedicated vision worker needs WebAssembly compilation.
            response.headers["Content-Security-Policy"]="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'none'"
        if path.replace("\\","/") in PUBLIC_MODEL_ASSETS and response.status_code in {200,206,304}:
            response.headers["Cache-Control"]="public, max-age=86400, must-revalidate"
            if response.status_code!=304 and suffix==".wasm":response.headers["Content-Type"]="application/wasm"
            if response.status_code!=304 and suffix==".mjs":response.headers["Content-Type"]="text/javascript"
            if response.status_code!=304 and suffix==".glb":response.headers["Content-Type"]="model/gltf-binary"
            return response
        supported={".css",".js",".woff2",".woff",".svg",".webp",".png",".jpg",".jpeg",".ico"}
        if response.status_code not in {200,206,304} or suffix not in supported:
            response.headers["Cache-Control"]="no-store"
            return response
        try:
            query=parse_qsl(scope.get("query_string",b"").decode("ascii"),keep_blank_values=True,max_num_fields=8)
        except (UnicodeDecodeError,ValueError):
            query=[]
        versioned=len(query)==1 and query[0][0]=="v" and re.fullmatch(r"[A-Za-z0-9_-]{1,100}",query[0][1])
        # Existing URLs use manually bumped versions rather than content hashes.
        # One-hour freshness reuses assets across navigations without pretending
        # they are immutable. Unversioned assets retain conditional revalidation.
        response.headers["Cache-Control"]="public, max-age="+("3600" if versioned else "0")+", must-revalidate"
        return response
