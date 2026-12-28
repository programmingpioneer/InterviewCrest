"""Read-only local push-candidate inventory; optionally copy an isolated clean snapshot.

Does not stage, commit, push, deploy, read ignored secrets, or use the live database.
Pattern rules are a baseline hygiene check, not a comprehensive secret scanner.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_DESIGN = {"design/report-stitch/automatic-engine.js", "design/report-stitch/automatic-rubrics.txt"}
TEXT = {".py", ".js", ".cjs", ".html", ".css", ".md", ".txt", ".json", ".ini", ".example", ".svg", ".yml", ".yaml", ".toml"}
PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "provider token": re.compile(r"(?:AIza[A-Za-z0-9_-]{35}|AQ\.[A-Za-z0-9_-]{40,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|sk-(?:proj-)?[A-Za-z0-9_-]{30,}|xkeysib-[A-Fa-f0-9]{32,}|AKIA[0-9A-Z]{16})"),
    "local user path": re.compile(r"(?i)[A-Z]:[\\/]+Users[\\/]+[^\\/\s\"']+"),
}
CREDENTIAL = re.compile(r"(?i)(?:mysql|postgresql|redis|mongodb)(?:\+[\w]+)?://[^\s:/]+:[^\s@]+@[^\s\"']+")
PRIVATE_DIRS = {".venv", "venv", ".git", ".playwright-mcp", ".agents", "legacy_reference", "__pycache__", "node_modules"}
PRIVATE_EXT = {".sqlite", ".sqlite3", ".db", ".pem", ".key", ".log", ".pyc", ".zip"}
def git_files(*args: str) -> set[str]:
    raw = subprocess.check_output(["git", "ls-files", *args, "-z"], cwd=ROOT)
    return {x for x in raw.decode("utf8", "surrogateescape").split("\0") if x}

def scan():
    tracked = git_files("--cached")
    untracked = git_files("--others", "--exclude-standard")
    candidates = []
    findings = []
    deleted = []
    for name in sorted(tracked | untracked):
        path = ROOT / name
        if not path.exists():
            if name in tracked: deleted.append(name)
            continue
        if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            findings.append((name, "unexpected file or symlink"))
            continue
        parts = Path(name).parts
        base = path.name.lower()
        if (any(p in PRIVATE_DIRS for p in parts)
                or path.suffix.lower() in PRIVATE_EXT
                or (base.startswith(".env") and base not in {".env.v2.example", ".env.example"})
                or base.startswith("client_secret")
                or (name.startswith("design/") and name not in ALLOWED_DESIGN)):
            findings.append((name, "local-only candidate"))
            continue
        if path.suffix.lower() in TEXT:
            text = path.read_text(encoding="utf8", errors="replace")
            for label, regex in PATTERNS.items():
                if regex.search(text):
                    findings.append((name, label))
            for match in CREDENTIAL.finditer(text):
                url = urlsplit(match.group())
                if not (name.startswith("tests/") and url.hostname == "example.invalid"):
                    findings.append((name, "credential URL"))
                    break
        candidates.append(name)
    return candidates, deleted, findings, tracked, untracked

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="copy only verified candidate files into a fresh temp directory")
    args = parser.parse_args()
    files, deleted, findings, tracked, untracked = scan()
    groups = Counter(name.split("/")[0] for name in files)
    size = sum((ROOT / name).stat().st_size for name in files)
    print(json.dumps({"candidate_files": len(files), "candidate_bytes": size, "tracked_deleted": deleted, "tracked_entries": len(tracked), "untracked_entries": len(untracked), "groups": dict(groups), "findings": findings}, indent=2))
    if findings:
        print("Review these filenames before any commit. No matched values are printed.")
        return 1
    if args.snapshot:
        dest = Path(tempfile.mkdtemp(prefix="ic-clean-candidate-"))
        for name in files:
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
            if hashlib.sha256(target.read_bytes()).digest() != hashlib.sha256((ROOT / name).read_bytes()).digest():
                raise RuntimeError("Copy verification failed: " + name)
        print("CLEAN_SNAPSHOT=" + str(dest))
    print("Candidate hygiene check passed. No Git index or remote changes.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
