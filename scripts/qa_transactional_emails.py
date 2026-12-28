"""Offline browser layout checks of synthetic email previews (not provider/client QA)."""
from scripts.preview_transactional_emails import generate_previews, SAMPLES
from playwright.sync_api import sync_playwright
import os

VIEWPORTS = [(320,640),(360,740),(390,844),(430,932),(768,1024),(1024,768),(1366,768),(1440,900),(1920,1080),(844,390)]


def check():
    out=generate_previews()
    edge=os.environ.get("IC_QA_EDGE", r"C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe")
    checks=0
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=edge,headless=True,args=["--disable-background-networking","--no-first-run"])
        for purpose in SAMPLES:
            for width,height in VIEWPORTS:
                page=browser.new_page(viewport={"width":width,"height":height})
                page.route("http**",lambda route: route.abort())
                page.goto((out/f"{purpose}.html").as_uri())
                size=page.evaluate("""() => ({doc:document.documentElement.scrollWidth, viewport:innerWidth, text:document.querySelector('h1').getBoundingClientRect().width, image:document.querySelector('img').naturalWidth, body:document.body.scrollHeight})""")
                assert size["doc"]<=width,(purpose,width,size)
                assert size["image"]==700 and size["text"]>0,(purpose,width,size)
                for href in page.locator("a").evaluate_all("(links)=>links.map(a=>a.getAttribute('href'))"):
                    assert href.startswith("#preview-disabled-"),href
                if width in (390,1366):
                    page.screenshot(path=str(out/f"{purpose}-{width}.png"),full_page=True)
                checks+=1
                page.close()
        browser.close()
    print(f"PASS {checks} Edge responsive layout checks; 8 screenshots: {out}")


if __name__ == "__main__":
    check()
