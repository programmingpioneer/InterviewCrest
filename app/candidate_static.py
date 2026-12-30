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
        if negotiate and response.status_code in {200,206,304}:
            response.headers.add_vary_header("Accept-Encoding")
        # Cache only repository-owned static presentation assets; never HTML,
        # JSON, text, developer exports, API records or error responses.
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
