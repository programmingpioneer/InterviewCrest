"""Exercise the actual camera model in a real browser, using a local test image.
No camera, microphone, cloud providers, face storage, or external browser requests.
Pass --portrait to use a licensed or owner-authorized local QA image.
"""
import argparse
import functools
import http.server
import json
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]/"app"/"static"


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--portrait",type=Path,required=True)
    parser.add_argument("--timeout-ms",type=int,default=60000)
    args=parser.parse_args()
    image=args.portrait.read_bytes()
    assert image[:2]==b"\xff\xd8" and len(image)<1_000_000
    from playwright.sync_api import sync_playwright

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self,*a,**kw):super().__init__(*a,directory=ROOT,**kw)
        def translate_path(self,path):
            path=urlsplit(path).path.removeprefix("/v2-static/")
            return super().translate_path("/"+path)
        def log_message(self,*_):pass
        def end_headers(self):
            if urlsplit(self.path).path=="/v2-static/face-detector/worker.js":
                self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'; worker-src 'none'")
            super().end_headers()
        def do_GET(self):
            if self.path=="/":
                body=b"<!doctype html><html><body>Private local vision test</body></html>"
                self.send_response(200);self.send_header("Content-Type","text/html")
                self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
            elif self.path=="/fixture.jpg":
                self.send_response(200);self.send_header("Content-Type","image/jpeg")
                self.send_header("Content-Length",str(len(image)));self.end_headers();self.wfile.write(image)
            else:super().do_GET()
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}"
    try:
      with sync_playwright() as p:
        browser=p.chromium.launch(channel="msedge",headless=True)
        page=browser.new_page()
        unexpected=[]
        page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else (unexpected.append("external request"),route.abort()))
        page.goto(base)
        result=page.evaluate("""async (budget)=>{
         const image=new Image();image.src="/fixture.jpg";await image.decode();
         const canvas=document.createElement("canvas");canvas.width=192;canvas.height=Math.round(192/image.width*image.height);
         if(canvas.height>256){canvas.height=256;canvas.width=Math.round(256/image.height*image.width)}
         const ctx=canvas.getContext("2d");ctx.drawImage(image,0,0,canvas.width,canvas.height);
         const worker=new Worker("/v2-static/face-detector/worker.js");
         const blurStatuses={};let seq=0,waiting=false,ready=false,failure=false,mask=false,maskCorrect=false,enhanced=false,face=false,poseObserved=false;
         const start=performance.now();let inference=[];
         worker.onmessage=({data:d})=>{
          if(d.type==="ready")ready=true;
          if(d.type==="unavailable")failure=true;
          if(d.type==="result"){
           waiting=false;blurStatuses[d.blurStatus||'unknown']=(blurStatuses[d.blurStatus||'unknown']||0)+1;
           if(d.faceLandmarks||d.faceBlendshapes||d.image||d.buffer)throw Error("private result emitted");
           if(d.engine==="mediapipe"){enhanced=true;face=!!d.face&&d.count===1;inference.push(d.ms)}
           if(['centered','shoulders','level'].includes(d.pose))poseObserved=true;
           if(d.mask&&d.mask.width>0&&d.mask.height>0&&d.mask.alpha instanceof Uint8Array&&d.mask.alpha.some(x=>x===255)&&d.mask.alpha.some(x=>x===0)){mask=true;if(d.face){const m=d.mask,center=m.alpha[Math.floor(d.face.y*m.height)*m.width+Math.floor(d.face.x*m.width)];maskCorrect=center>=200&&[m.alpha[0],m.alpha[m.width-1],m.alpha[m.alpha.length-m.width],m.alpha[m.alpha.length-1]].some(v=>v<64)}}
          }
         };
         while(performance.now()-start<budget&&!failure&&!(enhanced&&face&&mask&&maskCorrect&&poseObserved)){
          if(ready&&!waiting){const bytes=ctx.getImageData(0,0,canvas.width,canvas.height).data;waiting=true;worker.postMessage({type:"frame",width:canvas.width,height:canvas.height,buffer:bytes.buffer,seq:++seq,allowEnhanced:true,blur:true,pose:true},[bytes.buffer])}
          await new Promise(r=>setTimeout(r,400));
         }
         worker.terminate();return {enhanced,face,mask,maskCorrect,poseObserved,blurStatuses,frames:seq,inference_ms:inference.length?Math.round(inference.reduce((a,b)=>a+b,0)/inference.length):null,elapsed_ms:Math.round(performance.now()-start)};
        }""",args.timeout_ms)
        browser.close()
        print(json.dumps(result),flush=True)
        assert not unexpected
        assert result["enhanced"] and result["face"] and result["mask"] and result["maskCorrect"] and result["poseObserved"],"actual MediaPipe face and segmentation unavailable"
    finally:server.shutdown()

if __name__=="__main__":main()
