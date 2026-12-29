"""Static contracts paired with browser workflow checks."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class NavHomePolishTests(unittest.TestCase):
    def read(self, path):
        return (ROOT / path).read_text(encoding="utf-8")

    def test_mobile_menu_has_initial_markup_and_matching_footer_logo(self):
        shell = self.read("app/templates/stitch-public-exact-shell.html")
        self.assertIn('data-mobile-menu-ready="true"', shell)
        self.assertIn('id="ic-shared-toggle"', shell)
        self.assertIn('id="ic-shared-menu"', shell)
        for path in ("stitch-public-exact-shell.html", "guest-setup.html"):
            footer = self.read("app/templates/" + path).split('<footer id="footer"', 1)[1]
            self.assertIn('ic-footer-owner-logo', footer)
            self.assertIn('interviewcrest-owner-logo-hd.svg', footer)

    def test_current_workflow_and_honest_guest_copy(self):
        how = self.read("app/templates/public-how.html")
        self.assertIn('id="ic-how-workflow"', how)
        self.assertNotIn('Listen to Alex', how)
        self.assertNotIn('Keep practising as a guest', how)
        home = self.read("app/templates/stitch-home-content.html")
        self.assertIn('One free reference interview', home)
        self.assertIn('Illustrative score', home)
        self.assertIn('Pause preview', home)

    def test_shorter_destination_skeleton_retains_font_readiness(self):
        js = self.read("app/static/stitch-loading.js")
        self.assertNotIn('minimum=', js)
        self.assertIn('document.fonts?.ready', js)
        self.assertIn('hardTimer=setTimeout(finishStage,500)', js)
        self.assertIn('if(stage?.overlay===overlay)finishStage()', js)
