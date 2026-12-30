import argparse, threading, http.server, json
from urllib.parse import urlsplit
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path("app/static").resolve()
class Handler(http.server.SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=root,**kw)
 def translate_path(self,path):
  return super().translate_path("/"+urlsplit(path).path.removeprefix("/v2-static/"))
 def log_message(self,*_):pass
 def do_GET(self):
  if self.path=="/":
   self.send_response(200);self.send_header("Content-Type","text/html");self.end_headers();self.wfile.write(b"<html><body>Optional local sound QA</body></html>")
  else:super().do_GET()
 def end_headers(self):
  if urlsplit(self.path).path=="/v2-static/ambient-audio/worker.js":
   self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'none'")
  super().end_headers()
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}/"
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(channel="msedge",headless=True);page=b.new_page();external=[]
  page.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base) else (external.append("external"),r.abort()))
  page.goto(base)
  output=page.evaluate("""async()=>{async function check(noisy){const samples=new Float32Array(32000);if(noisy){let x=123456;for(let i=0;i<samples.length;i++){x=(Math.imul(1664525,x)+1013904223)>>>0;samples[i]=(x/4294967296*2-1)*.14}}const worker=new Worker('/v2-static/ambient-audio/worker.js');return await new Promise((resolve,reject)=>{const timer=setTimeout(()=>{worker.terminate();reject(Error('timeout'))},25000);worker.onmessage=({data:d})=>{if(d.kind==='ready')worker.postMessage({kind:'check',samples,rate:16000},[samples.buffer]);else if(d.kind==='result'){clearTimeout(timer);worker.terminate();if(Object.keys(d).length!==2)reject(Error('unexpected data'));else resolve(d.state)}else{clearTimeout(timer);worker.terminate();reject(Error('worker failed'))}};worker.postMessage({kind:'init'})})}return {quiet:await check(false),noise:await check(true)}}""")
  print(json.dumps(output),flush=True)
  assert output=={"quiet":"quiet","noise":"noise"},output
  assert not external
  b.close()
finally:server.shutdown()
