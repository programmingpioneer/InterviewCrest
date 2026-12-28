"""Complete device checks through the actual setup UI in isolated browser QA."""
from playwright.sync_api import expect

def complete_device_checks(page):
    if not page.locator("#ic-speech-enable").is_hidden():
        page.locator("#ic-speech-enable").click()
    expect(page.locator("#ic-speech-readiness")).to_contain_text("ready",timeout=95000)
    mic=page.locator("#mic-toggle")
    if mic.get_attribute("data-tested")!="true":
        mic.click();expect(mic).to_have_attribute("data-tested","true",timeout=15000)
    if mic.get_attribute("aria-pressed")=="true":mic.click()
    speaker=page.locator("#check-speaker")
    if speaker.get_attribute("data-tested")!="true":
        speaker.click();expect(speaker).to_have_attribute("data-tested","true",timeout=20000)
    expect(page.locator("#enter-room-btn")).to_be_enabled(timeout=8000)
