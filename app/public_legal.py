"""One source-derived legal center, with route-specific section entry."""
import os
from html import escape
from pydantic import EmailStr, TypeAdapter, ValidationError
from app.public_exact import render_exact_public
from app.modules.interviews.guest_routes import template
from app.modules.interviews.history import fill

TITLES={"/privacy":"Privacy Policy","/terms":"Terms of Service","/cookies":"Cookie Policy","/contact":"Contact Support"}

# Verified public Cloudflare Email Routing alias. A deployment can override
# it, or explicitly set IC_SUPPORT_EMAIL empty to use only the support form.
PUBLIC_SUPPORT_EMAIL="interviewcrest-support@programmingpioneer.com"


def support_email_link(label=None, css_class="font-mono text-mono-sm text-cobalt"):
    try:
        address=TypeAdapter(EmailStr).validate_python(os.environ.get("IC_SUPPORT_EMAIL",PUBLIC_SUPPORT_EMAIL))
    except ValidationError:
        return ""
    safe=escape(str(address),quote=True)
    text=escape(label) if label is not None else safe
    return f'<a class="{escape(css_class,quote=True)}" href="mailto:{safe}">{text}</a>'


def legal_page(path):
    channel=support_email_link() or '<span class="font-body text-body-sm text-ink">Use the support form. Direct email is not configured.</span>'
    content=fill(template("stitch-legal-content.html"),{"LEGAL_ROUTE":escape(path[1:],quote=True),"CONTACT_CHANNEL":channel})
    return render_exact_public(path,TITLES[path],"legal-center",content,
        '<link rel="stylesheet" href="/v2-static/stitch-legal.css?v=20261229-content">',
        '<script src="/v2-static/stitch-legal.js?v=20261229-content" defer></script>')
