"""One source-derived legal center, with route-specific section entry."""
import os
from html import escape
from pydantic import EmailStr, TypeAdapter, ValidationError
from app.public_exact import render_exact_public
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill

TITLES={"/privacy":"Privacy Policy","/terms":"Terms of Service","/cookies":"Cookie Policy","/contact":"Contact Support"}

def legal_page(path):
    try:
        address=TypeAdapter(EmailStr).validate_python(os.environ.get("IC_SUPPORT_EMAIL",""))
        safe=escape(str(address),quote=True)
        channel=f'<a class="font-mono text-mono-sm text-cobalt" href="mailto:{safe}">{safe}</a>'
    except ValidationError:
        channel='<span class="font-body text-body-sm text-ink">Use the support form. Direct email is not configured.</span>'
    content=fill(template("stitch-legal-content.html"),{"LEGAL_ROUTE":escape(path[1:],quote=True),"CONTACT_CHANNEL":channel})
    return render_exact_public(path,TITLES[path],"legal-center",content,
        '<link rel="stylesheet" href="/v2-static/stitch-legal.css?v=2">',
        '<script src="/v2-static/stitch-legal.js?v=2" defer></script>')
