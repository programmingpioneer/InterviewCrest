"""First-paint guest navigation for cookie-free public HTML responses.

A missing session cookie establishes only guest status, never identity.
A present cookie is untrusted until the normal navbar endpoint resolves it.
"""
import re
from fastapi import Request
from fastapi.responses import HTMLResponse


def initial_guest_nav(response: HTMLResponse, request: Request) -> HTMLResponse:
    if request.cookies.get("ic_session") or not isinstance(response, HTMLResponse):
        return response
    # Only the fixed shared header is changed; content and other headers remain
    # untouched. Public responses stay no-store and never contain credentials.
    match = re.search(rb'<header\b[^>]*\bdata-shared-navbar\b[^>]*>.*?</header>',
                      response.body, re.S)
    if not match:
        return response
    header = match.group()
    if b'data-account-state="pending"' not in header:
        return response
    header = header.replace(b'data-account-state="pending"', b'data-account-state="guest"', 1)
    header = header.replace(b'data-ic-session-link hidden', b'data-ic-session-link')
    header = re.sub(rb'(<span\b[^>]*\bdata-account-checking\b[^>]*)(>)',
                    rb'\1 hidden\2', header)
    response.body = response.body[:match.start()] + header + response.body[match.end():]
    response.headers["content-length"] = str(len(response.body))
    return response
