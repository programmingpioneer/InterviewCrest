"""Read-only owner pre-push gate. Never stage, commit, fetch, push, deploy or print secret data."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SECRET_FLAGS=("IC_LLM_GROQ_APPROVED_FOR_REAL_USERS","IC_VOICE_REAL_USERS_APPROVED",
              "IC_VOICE_ENABLED","IC_VOICE_USE_LLM_KEY","IC_STAGING_OPEN_REGISTRATION",
              "IC_ENABLE_STAGING_RUNTIME","IC_BETA_ACCESS_ENFORCE_DEV")
SECRET_FIELDS=("IC_SECRET_KEY","IC_DATABASE_URL","IC_R2_ACCESS_KEY_ID","IC_R2_SECRET_ACCESS_KEY",
               "IC_BREVO_API_KEY","IC_GOOGLE_CLIENT_ID","IC_GOOGLE_CLIENT_SECRET",
               "IC_LLM_API_KEY","IC_LLM_FALLBACK_API_KEY","IC_VOICE_API_KEY","IC_BETA_ACCESS_CODE")
SENSITIVE_PATH=re.compile(r"(?i)(?:^|/)(?:\.env(?:$|\.)|client_secret[^/]*\.json$)|\.(?:pem|key|pfx|p12)$")
JUNK_PATH=re.compile(r"(?i)(?:^|/)(?:\.playwright-mcp|qa-output|artifacts|captures|__pycache__|\.venv|venv|legacy_reference|\.agents)(?:/|$)|(?:screenshot|screen[_-]?shot|gofullpage|raw[_-]?audio|candidate[_-]?transcript|debug[_-]?dump)|\.(?:log|sqlite3?|db(?:-wal|-shm)?|wav|mp3|ogg|flac|m4a|webm|mp4|bak|tmp|pyc)$")
# High-confidence provider formats are NEVER excluded, even within tests.
KEY_FORMATS=tuple(re.compile(p) for p in (
    r"\bgsk_[A-Za-z0-9]{20,}",r"\bxkeysib-[A-Za-z0-9-]{20,}",r"\bAIza[A-Za-z0-9_-]{20,}",
    r"\bGOCSPX-[A-Za-z0-9_-]{20,}",r"\bAKIA[A-Z0-9]{16}\b",r"\b(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}",
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"))
URL_CREDENTIALS=re.compile(r"mysql\+pymysql://([^ \t\r\n:@]+):([^ \t\r\n@]+)@",re.I)
LITERAL=re.compile(r"(?i)\b(?:password|api[_-]?key|client[_-]?secret|access[_-]?token|secret[_-]?key|signing[_-]?secret|beta[_-]?code)\s*[:=]\s*['\"]([^'\"\r\n]+)['\"]")
TEXT_EXT={".py",".js",".ts",".jsx",".tsx",".html",".css",".md",".txt",".toml",".json",".yaml",".yml",".ini",".cfg",".ps1",".sh",".svg",".example",".xml",".csv"}
LIMIT=5*1024*1024

def git(*args,ok=(0,)):
    result=subprocess.run(["git","-C",str(ROOT),*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,"GIT_OPTIONAL_LOCKS":"0"})
    if result.returncode not in ok:raise RuntimeError("Git query failed")
    return result

def names(*args):
    return {p.decode("utf-8",errors="surrogateescape").replace("\\","/") for p in git(*args).stdout.split(b"\0") if p}

def is_safe_example(path):
    return path in (".env.staging.example",".env.v2.example",".env.example")

def is_synthetic(path,value):
    """Explicit placeholders in tests only; provider-key regex is evaluated first."""
    if not path.startswith("tests/"):return False
    return bool(re.search(r"(?i)(?:fixture|synthetic|mock|dummy|test|example|not.real|leak|invalid|fake|placeholder)",value)
                or value.startswith("{") or value in ("short","wrong","password","secret","missing","bad"))

def suspicious(path,content):
    if any(p.search(content) for p in KEY_FORMATS):return True
    for match in URL_CREDENTIALS.finditer(content):
        user,password=match.groups()
        if not is_synthetic(path,password) and not (password.startswith("{") or password.startswith("<")):return True
    # Literal credentials in executable source only (documentation often contains names/commands).
    if Path(path).suffix.lower() in {".py",".js",".ts",".ps1",".sh"}:
        for m in LITERAL.finditer(content):
            value=m.group(1)
            line=content[content.rfind("\n",0,m.start())+1:content.find("\n",m.end()) if content.find("\n",m.end())!=-1 else len(content)]
            registration_fixture=(path=="tests/test_registration.py" and "RegistrationInput(" in line and "@example.com" in line.lower())
            if registration_fixture:continue
            if not is_synthetic(path,value) and not (value.startswith(("$","{","<")) or value in ("","false","none")):return True
    return False

def read_blob(spec):
    result=git("cat-file","-s",spec,ok=(0,128))
    if result.returncode:return None
    if int(result.stdout)>LIMIT:raise ValueError("Blob too large for bounded scan")
    return git("show",spec).stdout

def inspect_files(staged,unstaged,outgoing):
    found=0;unscanned=0
    for path in sorted(staged|unstaged|outgoing):
        # All checked-out/staged tracked versions are scanned; no matched data ever printed.
        if Path(path).suffix.lower() not in TEXT_EXT and not is_safe_example(path):continue
        blobs=[]
        try:
            if path in staged:
                blob=read_blob(":"+path)
                if blob is not None:blobs.append(blob)
            if path in outgoing:
                blob=read_blob("HEAD:"+path)
                if blob is not None:blobs.append(blob)
            if path in unstaged:
                f=ROOT/path
                if f.is_file():
                    if f.is_symlink() or f.stat().st_size>LIMIT:raise ValueError()
                    blobs.append(f.read_bytes())
        except (ValueError,OSError,RuntimeError):
            unscanned+=1;continue
        if any(suspicious(path,b.decode("utf-8",errors="replace")) for b in blobs):found+=1
    return found,unscanned

def inspect_outgoing_history(base):
    """Check each outgoing revision, even a secret deleted by a later commit."""
    if not base:return 0,1,0
    commits=git("rev-list","--max-count=101",base+"..HEAD").stdout.decode().splitlines()
    if len(commits)>100:return 0,1,0
    found=unscanned=artifacts=0
    seen=set()
    for commit in commits:
        for path in names("diff-tree","--root","-m","--no-commit-id","--name-only","-r","-z",commit):
            if JUNK_PATH.search(path) or (SENSITIVE_PATH.search(path) and not is_safe_example(path)):
                artifacts+=1
            if Path(path).suffix.lower() not in TEXT_EXT and not is_safe_example(path):continue
            try:
                spec=commit+":"+path
                ident=git("rev-parse","--verify",spec,ok=(0,128))
                if ident.returncode:continue
                marker=(path,ident.stdout)
                if marker in seen:continue
                seen.add(marker)
                if len(seen)>2000:return found,unscanned+1,artifacts
                blob=read_blob(spec)
                if blob is not None and suspicious(path,blob.decode("utf-8",errors="replace")):found+=1
            except (ValueError,OSError,RuntimeError,UnicodeError):unscanned+=1
    return found,unscanned,artifacts

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent-file",type=Path,help="Owner-reviewed exact staged path manifest, one path per line, outside repo")
    parser.add_argument("--audit-only",action="store_true",help="Skip test execution; always blocks push")
    args=parser.parse_args(argv)
    failed=[]
    def check(label,valid,detail=""):
        print(("PASS" if valid else "BLOCK")+" "+label+(": "+detail if detail else ""))
        if not valid:failed.append(label)
    try:
        branch=git("branch","--show-current").stdout.decode().strip()
        check("Develop branch",branch.casefold()=="develop","Develop" if branch.casefold()=="develop" else "not Develop")
        staged=names("diff","--cached","--name-only","-z","--")
        unstaged=names("diff","--name-only","-z","--")
        untracked=names("ls-files","--others","--exclude-standard","-z")
        expected=set()
        if args.intent_file:
            expected={line.strip().replace("\\","/") for line in args.intent_file.read_text(encoding="utf-8-sig").splitlines() if line.strip() and not line.startswith("#")}
        check("Clean or explicitly reviewed staged paths",not unstaged and not untracked and staged==expected,
              f"{len(staged)} staged; {len(unstaged)} unstaged; {len(untracked)} untracked")
        tracked=names("ls-files","-z")
        ignored=all(git("check-ignore","-q","--",p,ok=(0,1)).returncode==0 for p in
                    (".env",".env.local",".env.staging","client_secret_preflight.json"))
        actual_secrets=[p for p in tracked if SENSITIVE_PATH.search(p) and not is_safe_example(p)]
        check("Secret files ignored and untracked",ignored and not actual_secrets,f"{len(actual_secrets)} tracked suspicious paths")
        refs=git("for-each-ref","--format=%(refname)","refs/remotes/origin").stdout.decode().splitlines()
        base=next((r for r in refs if r.casefold()=="refs/remotes/origin/develop"),None)
        outgoing=set();nonfastforward=True
        if base:
            outgoing=names("diff","--name-only","-z",base+"...HEAD","--")
            nonfastforward=git("merge-base","--is-ancestor",base,"HEAD",ok=(0,1)).returncode!=0
        check("Local origin/Develop base and fast-forward ancestry",bool(base) and not nonfastforward,
              "cached remote ref only; owner must fetch/recheck before pushing")
        flagged=[p for p in staged|outgoing if JUNK_PATH.search(p) or (SENSITIVE_PATH.search(p) and not is_safe_example(p))]
        check("No staged/outgoing debug, recording or secret artifacts",not flagged,f"{len(flagged)} suspicious paths")
        envfile=ROOT/".env.staging.example"
        vals=dict(line.split("=",1) for line in envfile.read_text(encoding="utf-8-sig").splitlines() if line and not line.startswith("#"))
        check("Blank secret template and OFF gates",all(vals.get(k)=="" for k in SECRET_FIELDS) and
              all(vals.get(k)=="false" for k in SECRET_FLAGS) and vals.get("IC_LLM_PROVIDER")=="" and
              vals.get("IC_LLM_FALLBACK_PROVIDER")=="" and vals.get("IC_VOICE_TTS_PROVIDER")=="browser")
        found,unscanned=inspect_files(staged,unstaged,outgoing)
        check("Credential-like changed tracked content",found==unscanned==0,f"{found} flagged; {unscanned} unscanned")
        history_found,history_unscanned,history_artifacts=inspect_outgoing_history(base)
        check("Outgoing commit history credential/artifact scan",history_found==history_unscanned==history_artifacts==0,
              f"{history_found} flagged; {history_unscanned} unscanned; {history_artifacts} artifact paths")
        check("RELEASE HOLD docs",all("RELEASE HOLD" in (ROOT/p).read_text(encoding="utf-8-sig")
              for p in ("docs/RENDER_STAGING_CHECKLIST.md","docs/PHASE2_STATUS.md","docs/OWNER_DEPLOY_RUNBOOK.md")))
        check("Current process has no enabled real-provider approvals or keys",
              all(os.environ.get(k,"false").lower()=="false" for k in SECRET_FLAGS if k!="IC_ENABLE_STAGING_RUNTIME")
              and all(not os.environ.get(k) for k in ("IC_LLM_API_KEY","IC_LLM_FALLBACK_API_KEY","IC_VOICE_API_KEY")))
    except (OSError,RuntimeError,ValueError,UnicodeError):
        check("Read-only repository inspection",False,"could not complete; no raw error printed")
    if args.audit_only:
        check("Full test suite",False,"not executed by audit-only mode")
    else:
        # Do not inherit actual application provider config. Tests use disposable fixtures.
        env={k:v for k,v in os.environ.items() if not k.startswith("IC_")}
        env["PYTHONDONTWRITEBYTECODE"]="1"
        try:
            proc=subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-q"],
                cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600)
            output=proc.stdout.decode("utf-8",errors="replace")
            count=re.findall(r"Ran (\d+) tests?",output)
            summary=count[-1] if count else "unknown"
            check("Full test suite",proc.returncode==0 and bool(count) and bool(re.search(r"(?m)^OK(?:\s|$)",output)),
                  f"{summary} tests; exit {proc.returncode} (raw output withheld)")
        except (OSError,subprocess.TimeoutExpired):
            check("Full test suite",False,"could not run to completion")
    print("BLOCKED: owner action required; no push performed." if failed else "PASS: local checks only; owner approval and fresh remote checks still required; no push performed.")
    return 1 if failed else 0

if __name__=="__main__":raise SystemExit(main())
