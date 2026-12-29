"""Auth page layout contracts; actual viewport acceptance uses qa_auth_compact."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AuthCompactLayoutTests(unittest.TestCase):
    def test_all_auth_pages_load_the_scoped_compact_layout(self):
        for name in ("login-exact", "register-exact", "verify-email", "forgot-password", "reset-password"):
            content = (ROOT / "app/templates" / (name + ".html")).read_text(encoding="utf-8")
            self.assertIn("/v2-static/ic-auth-compact.css?v=", content, name)
            self.assertIn('class="ic-signup-shell', content if name.endswith("password") else content.replace("min-h-[1024px] flex flex-col ", ""))

    def test_auth_layout_uses_natural_page_height_and_touch_targets(self):
        css = (ROOT / "app/static/ic-auth-compact.css").read_text(encoding="utf-8")
        self.assertIn("min-height:100dvh", css)
        self.assertIn("min-height:44px", css)
        self.assertIn("@media(max-height:500px)", css)
        self.assertNotIn("overflow-y:hidden", css)

    def test_sign_up_keeps_terms_and_email_verification(self):
        content = (ROOT / "app/templates/register-exact.html").read_text(encoding="utf-8")
        self.assertIn('id="agree-terms"', content)
        self.assertIn('href="/terms"', content)
        self.assertIn('href="/privacy"', content)
        self.assertIn("{{VERIFICATION_NOTICE}}", content)
