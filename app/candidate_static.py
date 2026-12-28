"""Static candidate assets; never include developer Studio exports."""
from pathlib import Path
import re
from urllib.parse import parse_qsl
from fastapi.staticfiles import StaticFiles
ROOT=Path(__file__).resolve().parent

class CandidateStaticFiles(StaticFiles):
    """Development-only Studio exports are not candidate-facing assets."""
    def lookup_path(self,path):
        full,stat=super().lookup_path(path)
        if stat is not None and Path(full).resolve().is_relative_to((ROOT/"static"/"studio-preview").resolve()):
            return "",None
        return full,stat



    async def get_response(self,path,scope):
        response=await super().get_response(path,scope)
        # Cache only repository-owned static presentation assets; never HTML,
        # JSON, text, developer exports, API records or error responses.
        suffix=Path(path).suffix.lower()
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
