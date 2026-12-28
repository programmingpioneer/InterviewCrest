"""One source of truth for the distinct Topic and Role workspace URL boundaries."""
from urllib.parse import urlencode
from .router import plan

def request_workspace(path):
    first=path.split("/",2)[1]
    return {"topic-interview":"topic","role-interview":"role"}.get(first)

def session_workspace(session):
    saved=plan(session)
    if saved.get("topic"):return "topic"
    if saved.get("practice")=="role":return "role"
    return None

def workspace_path(kind, section="", **query):
    if kind not in ("topic","role"):raise ValueError("Unknown workspace")
    path=f"/{kind}-interview"+("/"+section if section else "")
    return path+("?" + urlencode(query,safe="/") if query else "")
