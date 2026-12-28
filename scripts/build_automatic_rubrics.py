from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.modules.learning.practice import PRACTICE
from app.modules.learning.lessons import LESSONS
lines=Path('design/report-stitch/automatic-rubrics.txt').read_text(encoding='utf8').strip().splitlines()
assert len(lines)%5==0
data={}
def parse(line):
 out=[]
 for c in line.split(';'):
  label,terms=c.split('~',1);out.append({'label':label,'terms':terms.split('|')})
 assert len(out)==3
 return out
for i in range(0,len(lines),5):
 key=lines[i]
 assert key in PRACTICE, key
 data[key]={'topic':[{'question':q,'outline':a,'checks':parse(lines[i+j+1])} for j,(q,a) in enumerate(PRACTICE[key])],
  'role':{'question':LESSONS[key]['example']+' '+LESSONS[key]['prompt'],'outline':LESSONS[key]['concept']+' '+LESSONS[key]['example'],'checks':parse(lines[i+4].removeprefix('role:'))}}
assert data.keys()==PRACTICE.keys()
Path('app/modules/evaluation/reference_rubrics.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
engine=Path('design/report-stitch/automatic-engine.js').read_text(encoding='utf8')
Path('app/static/automatic-rubrics.js').write_text('/* Generated from question-specific reference checks. No external AI calls. */\nconst DATA='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n'+engine,encoding='utf8')
print(len(data),'guide rubrics,',sum(len(x['topic']) for x in data.values()),'topic questions and',len(data),'role scenario rubrics')
