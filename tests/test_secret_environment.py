"""Regression scan for accidentally committed real-looking active credentials."""
import re
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
class SecretEnvironmentTests(unittest.TestCase):
    def test_active_source_no_credential_shaped_literals(self):
        patterns=(r"(?i)\\bgsk_[A-Za-z0-9]{20,}",r"(?i)\\bxkeysib-[A-Za-z0-9-]{20,}",
            r"\\bAIza[A-Za-z0-9_-]{20,}",r"\\bGOCSPX-[A-Za-z0-9_-]{20,}",
            r"\\bAKIA[A-Z0-9]{16}\\b",r"\\b(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}",
            r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
            r"mysql\\+pymysql://[^\\s:]+:[^\\s@]+@")
        # Python raw strings above use single regex escape; normalize literal escape in fixture.
        patterns=tuple(v.replace("\\\\","\\") for v in patterns)
        paths=[p for p in (ROOT/"app").rglob("*") if p.suffix in (".py",".js",".html",".css")]
        paths.append(ROOT/"scripts/launch_staging_workspace.py")
        findings=[]
        for p in paths:
            for i,line in enumerate(p.read_text(encoding="utf-8-sig",errors="replace").splitlines(),1):
                if any(re.search(pattern,line) for pattern in patterns):
                    findings.append(f"{p.relative_to(ROOT)}:{i}")
        self.assertFalse(findings,findings) # Never echo matched secret text.
    def test_staging_template_is_blank_and_flags_off(self):
        p=ROOT/".env.staging.example"
        values=dict(line.split("=",1) for line in p.read_text(encoding="utf-8-sig").splitlines() if line and not line.startswith("#"))
        for key in ("IC_SECRET_KEY","IC_DATABASE_URL","IC_R2_ACCESS_KEY_ID","IC_R2_SECRET_ACCESS_KEY",
                    "IC_BREVO_API_KEY","IC_GOOGLE_CLIENT_ID","IC_GOOGLE_CLIENT_SECRET",
                    "IC_LLM_API_KEY","IC_LLM_FALLBACK_API_KEY","IC_VOICE_API_KEY","IC_BETA_ACCESS_CODE",
                    "IC_STAGING_DB_HOST","IC_STAGING_DB_PORT","IC_STAGING_DB_NAME","IC_STAGING_DB_USER",
                    "IC_R2_ENDPOINT","IC_R2_BUCKET","IC_STAGING_EMAIL_FROM","IC_GOOGLE_REDIRECT_URI"):
            self.assertIn(key,values);self.assertEqual(values[key],"",key)
        for key in ("IC_LLM_GROQ_APPROVED_FOR_REAL_USERS","IC_VOICE_REAL_USERS_APPROVED","IC_VOICE_ENABLED",
                    "IC_VOICE_USE_LLM_KEY","IC_STAGING_OPEN_REGISTRATION","IC_ENABLE_STAGING_RUNTIME","IC_BETA_ACCESS_ENFORCE_DEV"):
            self.assertEqual(values[key],"false",key)
        self.assertEqual(values["IC_BETA_ACCESS_COOKIE_DAYS"],"14")
        self.assertIn(".env\n",(ROOT/".gitignore").read_text(encoding="utf-8"))
