"""Generate role preparation cards from the exact question-plan lesson mapping."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.modules.interviews.router import ROLE_LESSONS,GENERAL_LESSONS
from app.modules.learning.lessons import LESSONS
mapping=dict(ROLE_LESSONS);mapping["general-hr"]=GENERAL_LESSONS
data={slug:[{"key":key,"title":LESSONS[key]["title"],"summary":LESSONS[key]["concept"].split(". ",1)[0].rstrip(".")+"."} for key in keys] for slug,keys in mapping.items()}
(ROOT/"app/static/role-preparation.json").write_text(json.dumps({"roles":data,"fallback":data["general-hr"]},ensure_ascii=False,separators=(",",":")),encoding="utf-8")
print("Role skill previews generated:",len(data))
