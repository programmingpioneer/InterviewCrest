"""Opt-in owner phone bridge: localhost only, no LAN listener or firewall changes.
Pair/authorize the specific phone once using ADB; no scanning or connecting to
arbitrary discovered devices. The VS Code launcher then reuses that authorized
phone whenever it is connected (USB or paired wireless debugging).
"""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import threading

PORT="tcp:8778"
INVALID_IDS={"","unknown","null","0123456789","1234567890"}

def config_path():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "InterviewCrest" / "mobile-bridge.json"

def find_adb():
    candidates=[shutil.which("adb"),r"D:\\scrcpy-win64-v3.3.4\\adb.exe",str(Path.home()/"AppData/Local/Android/Sdk/platform-tools/adb.exe")]
    return next((str(p) for p in candidates if p and Path(p).is_file()),None)

def runner(adb):
    def run(*args):
        result=subprocess.run([adb,*args],capture_output=True,text=True,timeout=5,check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        return result.stdout.strip()
    return run

def device_hash(value):
    value=value.strip()
    if value.casefold() in INVALID_IDS or len(value)>128 or any(c.isspace() for c in value):
        return None
    return sha256(value.encode()).hexdigest()

def transports(lines):
    return [parts[0] for line in lines.splitlines() if len(parts:=line.split())>=2 and parts[1]=="device"]

def authorized_transports(lines, identity, expected):
    result=[]
    for serial in transports(lines):
        try:
            if identity(serial)==expected:result.append(serial)
        except (OSError,subprocess.SubprocessError,ValueError):
            continue
    return result

def installed_mapping(lines):
    return any(line.split()[-2:]==[PORT,PORT] for line in lines.splitlines())

class Bridge:
    def __init__(self,run,expected):
        self.run=run;self.expected=expected;self.owned=set();self.ready=set()
    def identity(self,serial):
        return device_hash(self.run("-s",serial,"shell","getprop","ro.serialno"))
    def connected(self):
        return authorized_transports(self.run("devices"),self.identity,self.expected)
    def tick(self):
        connected=self.connected()
        # Refuse ambiguous multiple transports for the same handset.
        if len(connected)!=1:
            self.ready.clear();return
        serial=connected[0]
        mappings=self.run("-s",serial,"reverse","--list")
        if not installed_mapping(mappings):
            if any(len(parts:=line.split())>=2 and parts[-2]==PORT for line in mappings.splitlines()):
                return # Never override a different mapping.
            self.run("-s",serial,"reverse","--no-rebind",PORT,PORT)
            self.owned.add(serial)
        if serial not in self.ready:
            self.ready={serial}
            print("Mobile preview bridge ready: http://localhost:8778/ (authorized handset)",flush=True)
    def cleanup(self):
        try:
            for serial in self.connected():
                if serial in self.owned and installed_mapping(self.run("-s",serial,"reverse","--list")):
                    self.run("-s",serial,"reverse","--remove",PORT)
        except (OSError,subprocess.SubprocessError,ValueError):
            pass

def start_mobile_bridge():
    """Start an opt-in watcher and return a bounded cleanup callback."""
    saved=config_path()
    if not saved.is_file():return lambda:None
    try:
        expected=json.loads(saved.read_text(encoding="utf-8"))["device_hash"]
        if not isinstance(expected,str) or len(expected)!=64 or any(c not in "0123456789abcdef" for c in expected):raise ValueError()
        adb=find_adb()
        if not adb:raise ValueError()
        bridge=Bridge(runner(adb),expected)
    except (OSError,ValueError,KeyError,TypeError):
        print("Mobile bridge configuration unavailable; desktop continues.",flush=True)
        return lambda:None
    stop=threading.Event()
    def watch():
        while not stop.is_set():
            try:bridge.tick()
            except (OSError,subprocess.SubprocessError,ValueError):pass
            stop.wait(6)
    thread=threading.Thread(target=watch,name="ic-mobile-bridge",daemon=True);thread.start()
    def cleanup():
        stop.set();thread.join(timeout=6)
        if not thread.is_alive():bridge.cleanup()
    return cleanup

def authorize(serial):
    adb=find_adb()
    if not adb:raise ValueError("ADB unavailable")
    run=runner(adb)
    if serial not in transports(run("devices")):raise ValueError("Phone not authorized/connected")
    fingerprint=device_hash(run("-s",serial,"shell","getprop","ro.serialno"))
    if not fingerprint:raise ValueError("Unique device identity unavailable; do not authorize")
    model=run("-s",serial,"shell","getprop","ro.product.model")
    # Explicit CLI invocation is the owner opt-in; no secrets or transport PIN saved.
    if not model or len(model)>100:raise ValueError("Device model unavailable")
    path=config_path();path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps({"device_hash":fingerprint}),encoding="utf-8");os.replace(tmp,path)
    print("Authorized mobile bridge:",model,flush=True)
    Bridge(run,fingerprint).tick()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorize-device",required=True,help="Exact transport shown by adb devices, after verifying it is your handset")
    args=parser.parse_args()
    try:authorize(args.authorize_device)
    except (OSError,subprocess.SubprocessError,ValueError):
        print("Mobile bridge could not be enabled. Verify handset connection and authorization; desktop remains available.")
        return 1
    return 0

if __name__=="__main__":raise SystemExit(main())
