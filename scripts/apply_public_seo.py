"""Apply real per-page descriptions, canonical links, and social metadata to public HTML."""
from pathlib import Path
import sys,re
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.seo import metadata,indexable,PLANNED_TRACKS
from app.modules.learning.lessons import LESSONS
from render_public_tracks import INFO,guide_title
static=ROOT/'app/static'
def insert(path,title,description,article=False):
 p=static/path.removeprefix('/v2-static/')
 s=p.read_text(encoding='utf8')
 head,body=s.split('</head>',1)
 head=re.sub(r'<meta\b[^>]*(?:name="(?:description|robots)"|property="og:[^"]+")[^>]*>','',head,flags=re.I)
 head=re.sub(r'<link\b[^>]*rel="canonical"[^>]*>','',head,flags=re.I)
 head+=metadata(path,title,description,allowed=indexable(path),article=article)
 p.write_text(head+'</head>'+body,encoding='utf8')
for slug,(title,_,__,description) in INFO.items():
 insert('/v2-static/public-tracks/'+slug+'.html',title,description)
for key,row in LESSONS.items():
 title=guide_title(key)
 intro=row["concept"].split(". ",1)[0].rstrip(".")+"."
 desc=(f"Study {title}: {intro} Includes a worked example and three interview practice questions.")
 if len(desc)>185:desc=f"Study {title} with a clear core concept, worked example, common mistakes and three interview practice questions."
 insert('/v2-static/public-guides/'+key+'.html',title,desc,article=True)
print("SEO metadata applied to 7 track pages and 24 topic guides.")
