"""Generate offline sample HTML files; no actual recipients, credentials or sending."""
from pathlib import Path
from tempfile import gettempdir
from shutil import copyfile
from app.integrations.email_templates import render_email

SAMPLES = {
    "welcome": "",
    "verification": "012345",
    "password_reset": "fixture_reset_token",
    "account_deletion": "987654",
}


def generate_previews():
    output = Path(gettempdir()) / "interviewcrest-email-previews"
    output.mkdir(exist_ok=True)
    static = Path(__file__).resolve().parents[1] / "app" / "static"
    logo = "interviewcrest-email-logo.jpg"
    copyfile(static / logo, output / logo)
    names = []
    for purpose, value in SAMPLES.items():
        content = render_email(purpose, value, "https://stage.example.com", synthetic=True)
        html = content.html.replace("https://stage.example.com/v2-static/" + logo, logo)
        # Disable sample CTAs explicitly; previews must not send traffic.
        html = html.replace('href="https://stage.example.com/', 'href="#preview-disabled-')
        (output / f"{purpose}.html").write_text(html, encoding="utf-8")
        (output / f"{purpose}.txt").write_text(content.text, encoding="utf-8")
        names.append(f'<li><a href="{purpose}.html">{content.subject}</a> &middot; <a href="{purpose}.txt">Plain text</a></li>')
    (output / "index.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>InterviewCrest email previews</title><body style="font:16px/1.8 Arial,sans-serif;color:#0f172a;max-width:680px;margin:32px auto;padding:16px;background:#f8fafc"><h1>InterviewCrest email previews</h1><p>Synthetic samples only. Buttons are disabled. Nothing has been sent.</p><ul>' + "".join(names) + '</ul></body></html>', encoding="utf-8")
    return output


if __name__ == "__main__":
    print(generate_previews() / "index.html")
