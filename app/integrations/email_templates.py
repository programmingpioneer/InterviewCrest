"""Stitch-derived transactional mail body, rendered as email-safe tables.

Inbox metadata belongs to the mail client, not the message body. No network
requests are performed here; the sender owns authorization and delivery.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from urllib.parse import quote
import re


@dataclass(frozen=True)
class EmailContent:
    subject: str
    text: str
    html: str


# Editorial Cobalt / Teal tokens from the four approved Stitch code exports.
COBALT, TEAL = "#1E40AF", "#006A61"
INK, MUTED = "#181C1F", "#4B5563"
CANVAS, ALT, BORDER = "#F7F9FD", "#EEF2F8", "#D8DFEC"
DANGER, DANGER_SOFT = "#BA1A1A", "#FDECEC"
MONO = "Consolas,'Courier New',monospace"


def render_email(purpose: str, value: str, base_url: str, *, synthetic=False, preview_only=False) -> EmailContent:
    if preview_only and (not synthetic or purpose != "welcome"):
        raise ValueError("Preview-only is restricted to a synthetic welcome email")
    base = base_url.rstrip("/")
    if purpose in ("verification", "account_deletion"):
        if not re.fullmatch(r"[0-9]{6}", value):
            raise ValueError("Invalid verification payload")
        deletion = purpose == "account_deletion"
        subject = "Confirm your account deletion request" if deletion else "Verify your InterviewCrest account"
        title = "Confirm account deletion request" if deletion else "Verify your email address"
        subtitle = "Account Deletion Verification" if deletion else "One-Time Passcode"
        badge = "Sensitive Action" if deletion else "Single-use OTP"
        preheader = "Review your account deletion request." if deletion else "Complete your account verification."
        intro = (
            'Enter the 6-digit confirmation code below in the <strong class="primary">Delete Account</strong> screen to submit your account deletion request.'
            if deletion else
            'Enter the 6-digit verification code below on the <strong class="primary">Verify Email</strong> screen to activate your InterviewCrest account.'
        )
        prefix = "Your code is "  # Kept in plain text, never subject/preheader.
        note = (
            "Do not share this code. Confirming submits a deletion request for review; it does not delete data immediately."
            if deletion else
            "Never share this code. InterviewCrest will not ask for it outside the verification screen."
        )
        text = f"{subject}. {prefix}{value}. Valid for 10 minutes from the request. {note} If you did not request this, ignore this email."
        expiry = (
            'Expires in <strong>10 minutes</strong> from the request &middot; Do not share this code.'
            if deletion else
            'Valid for <strong>10 minutes</strong> from the request &middot; Do not share this code.'
        )
        content = _otp_box(value, deletion, expiry)
        if deletion:
            content += _box(
                '<strong class="primary">Deletion request</strong><br>Account and workspace data are reviewed before removal. Confirming the code submits the request.',
                canvas=True,
            )
            warning = (
                f'<strong style="color:{DANGER};">Didn&#39;t request this?</strong> Do not share this code. '
                f'Ignore the request and <a href="{escape(base, quote=True)}/forgot-password" style="color:{COBALT};font-weight:bold;">reset your password</a> if you suspect unauthorized access.'
            )
        else:
            content += _box(
                '<strong class="primary">Account verification</strong><br>This code can be used once and only on the Verify Email screen.',
                canvas=False,
            )
            warning = "If you did not request this code, you can safely ignore this email. No account change is authorised until the code is verified."
        body = _heading(title, intro) + content + _notice(warning)
        return _mail(subject, text, preheader, subtitle, badge, body, base,
                     synthetic=synthetic, danger=deletion)
    if purpose == "password_reset":
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
            raise ValueError("Invalid recovery payload")
        subject = "Reset your InterviewCrest password"
        link = f"{base}/reset-password#token={quote(value, safe='')}"
        text = f"Open this link to reset your password: {link}. It expires in 15 minutes from the request. Use once. If you did not request this, ignore this email."
        intro = "We received a request to reset your InterviewCrest password. Click the button below to choose a new password."
        action = _box(_button(link, "Reset password") +
            '<p class="muted" style="margin:12px 0 0;text-align:center;font-size:13px;line-height:20px;">This recovery link expires in <strong class="primary">15 minutes</strong> from the request. It can only be used once.</p>', canvas=True, roomy=True)
        fallback = _box(
            '<strong class="primary" style="font-size:12px;">Button not working? Copy this link:</strong>'
            f'<p style="margin:5px 0 0;color:{COBALT};font-family:{MONO};font-size:12px;line-height:19px;word-break:break-all;overflow-wrap:anywhere;">{escape(link)}</p>',
            canvas=False,
        )
        body = _heading("Reset your password", intro) + action + fallback + _notice(
            "If you didn&#39;t request a password reset, you can safely ignore this email. Your existing password and saved interviews remain unchanged."
        )
        return _mail(subject, text, "A password reset was requested for your account.",
                     "Account Recovery", "One-time link", body, base, synthetic=synthetic)
    if purpose == "welcome":
        if not isinstance(value,str) or len(value)>120 or any(ord(c)<32 or ord(c)==127 or c in "<>" for c in value):
            raise ValueError("Invalid welcome payload")
        return _welcome(base, name=value.strip(), synthetic=synthetic, preview_only=preview_only)
    raise ValueError("Unsupported mail purpose")


def _heading(title, intro):
    return (
        f'<h1 class="primary headline" style="margin:0 0 8px;color:{INK};font-size:26px;line-height:32px;font-weight:700;letter-spacing:-.5px;">{escape(title)}</h1>'
        f'<p class="muted" style="margin:0 0 24px;color:{MUTED};font-size:16px;line-height:26px;">{intro}</p>'
    )


def _box(content, *, canvas, roomy=False):
    bg = CANVAS if canvas else ALT
    padding = "24px" if roomy else "12px 16px"
    radius = "24px" if roomy else "16px"
    return (f'<table class="panel" role="presentation" width="100%" cellspacing="0" cellpadding="0" '
            f'style="margin:0 0 24px;background:{bg};border:1px solid {BORDER};border-radius:{radius};">'
            f'<tr><td class="muted box-padding" style="padding:{padding};color:{MUTED};font-size:13px;line-height:20px;">{content}</td></tr></table>')


def _otp_box(value, deletion, expiry):
    color = DANGER if deletion else COBALT
    bg = DANGER_SOFT if deletion else CANVAS
    edge = "#F7B6B6" if deletion else BORDER
    label = "DELETION CONFIRMATION OTP" if deletion else "VERIFICATION CODE"
    digits = []
    for index, digit in enumerate(value):
        if index:
            if index == 3:
                digits.append(f'<td class="otp-separator" width="7%" style="color:{color};font-family:{MONO};font-weight:bold;text-align:center;">-</td>')
            else:
                digits.append('<td class="otp-gap" width="3%" aria-hidden="true">&nbsp;</td>')
        digits.append(f'<td class="otp-digit" width="13%" height="54" style="background:#ffffff;border:1px solid {edge};border-radius:16px;text-align:center;color:{color};font-family:{MONO};font-size:24px;line-height:30px;font-weight:700;">{digit}</td>')
    return f'''<table class="panel {'danger-panel' if deletion else ''}" role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 24px;background:{bg};border:1px solid {edge};border-radius:24px;">
<tr><td align="center" class="otp-panel" style="padding:24px 14px;">
<p class="{'danger-text' if deletion else 'muted'}" style="margin:0 0 16px;color:{color if deletion else MUTED};font-family:{MONO};font-size:12px;line-height:18px;letter-spacing:.5px;">{label}</p>
<table class="otp-row" role="presentation" aria-label="6-digit code {escape(value)}" width="100%" cellspacing="0" cellpadding="0" style="width:100%;max-width:364px;table-layout:fixed;margin:auto;"><tr>{''.join(digits)}</tr></table>
<p class="{'danger-text' if deletion else 'muted'}" style="margin:16px 0 0;color:{color if deletion else MUTED};font-size:13px;line-height:20px;">{expiry}</p>
</td></tr></table>'''


def _button(url, label):
    # Rounded full-width reference CTA; no web fonts, scripts or CSS-only icon.
    return (f'<table role="presentation" cellspacing="0" cellpadding="0" width="100%"><tr>'
            f'<td align="center" bgcolor="{COBALT}" style="background:{COBALT};border-radius:999px;mso-padding-alt:14px 18px;">'
            f'<a class="btn" href="{escape(url, quote=True)}" style="display:block;padding:14px 18px;color:#ffffff;background:{COBALT};border-radius:999px;font-size:14px;line-height:20px;font-weight:bold;text-align:center;text-decoration:none;mso-padding-alt:0;">{escape(label)}</a>'
            '</td></tr></table>')


def _notice(content):
    return f'<p class="muted" style="margin:0;color:{MUTED};font-size:13px;line-height:20px;">{content}</p>'


def _welcome(base, *, name="", synthetic=False, preview_only=False):
    subject = "Welcome to InterviewCrest"
    intro = "Your candidate workspace is ready. Pick a role track, check your camera and microphone, then practise out loud with follow-up questions and review your feedback."
    if name:intro=f"Hello {name}, "+intro[0].lower()+intro[1:]
    url = "#preview-only" if preview_only else base + "/guest/setup"
    devices = "#preview-only" if preview_only else base + "/interview/devices"
    text = f"{subject}! {intro} Choose a role and speaking budget, speak out loud, then review your feedback. "
    text += "Start practising button: visual sample only." if preview_only else f"Start here: {url}. Camera & microphone setup: {devices}."
    rows = [
        ("01", "#E8EEFF", COBALT, "1. Choose Role &amp; Speaking Budget", "Pick a 1, 5, or 15 minute active speaking budget."),
        ("02", "#E3F4F1", TEAL, "2. Speak Out Loud with Live Camera", "Check your devices and answer follow-up questions out loud."),
        ("03", "#E8EEFF", COBALT, "3. Review Your Feedback Report", "Review the evidence, see what went well and what to practise next."),
    ]
    steps = []
    for i, (number, color, tint, title, detail) in enumerate(rows):
        line = f'border-top:1px solid {BORDER};' if i else ""
        steps.append(f'''<tr><td width="52" valign="middle" class="step" style="padding:16px 0 16px 16px;{line}">
<span style="display:block;width:36px;height:36px;line-height:36px;text-align:center;background:{color};color:{tint};border-radius:12px;font-family:{MONO};font-size:13px;font-weight:bold;">{number}</span>
</td><td class="step" valign="middle" style="padding:16px 16px 16px 12px;{line}"><strong class="primary" style="color:{INK};font-size:14px;line-height:20px;">{title}</strong><br><span class="muted" style="font-size:13px;line-height:20px;color:{MUTED};">{escape(detail)}</span></td></tr>''')
    quick_start = f'<table class="panel" role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 28px;background:{CANVAS};border:1px solid {BORDER};border-radius:24px;">{"".join(steps)}</table>'
    secondary = _notice(f'<span style="display:block;text-align:center;margin-top:12px;">Or check your <a href="{escape(devices, quote=True)}" style="color:{COBALT};font-weight:bold;">Camera &amp; Microphone Setup</a> first</span>')
    body = _heading("Welcome aboard!", escape(intro)) + quick_start + _button(url, "Start practising") + secondary
    return _mail(subject, text, "Your workspace is ready. Start your first practice interview.",
                 "Voice-First Interview Studio", "Workspace Ready", body, base,
                 synthetic=synthetic, preview_only=preview_only, welcome=True)


def _mail(subject, text, preheader, subtitle, badge, body, base, *,
          synthetic=False, preview_only=False, danger=False, welcome=False):
    # Subject/sender/recipient/inbox chrome are displayed by the receiving
    # client. Do not reproduce the mock inbox, expose OTP in the subject,
    # claim fake location/device metadata or display hardcoded recipient data.
    if preview_only or base.endswith(".invalid") or base=="http://localhost:8778":
        brand = '<span style="color:#ffffff;font-size:20px;line-height:26px;font-weight:bold;">Interview<span style="color:#93c5fd;">Crest</span></span>'
    else:
        brand = f'<img src="{escape(base, quote=True)}/v2-static/interviewcrest-email-logo.jpg" alt="InterviewCrest" width="196" height="57" style="display:block;width:196px;max-width:100%;height:auto;color:#fff;font-size:18px;font-weight:bold;border:0;">'
    badge_bg, badge_color, badge_border = ("#FDECEC", DANGER, "#FDECEC") if danger else ("#21262B", "#B8C0CC", "#2D3339")
    synthetic_note = ""
    if synthetic:
        text += " Email preview only; no real account or security action is affected."
        synthetic_note = '<p class="muted" style="margin:0 0 12px;color:#6b7280;font-size:11px;line-height:16px;">Email preview &middot; No account changes.</p>'
    year = datetime.now(timezone.utc).year
    footer = f"&copy; {year} InterviewCrest" + ("" if welcome else " Security")
    footer_right = "1, 5, or 15 min speaking budgets" if welcome else "Automated message &middot; Do not reply"
    html = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark"><title>{escape(subject)}</title>
<style>
@media only screen and (max-width:480px) {{
 .outer{{padding:8px 6px!important}}.banner{{padding:16px!important}}.main{{padding:22px 16px!important}}.headline{{font-size:23px!important;line-height:29px!important}}
 .foot-cell{{display:block!important;width:100%!important;text-align:left!important}}
 .subtitle-cell{{font-size:11px!important;line-height:16px!important}}.footer{{padding:12px 16px!important}}.footer-right{{padding-top:4px!important}}
 .otp-gap{{width:3%!important}}.otp-separator{{width:7%!important}}.otp-digit{{height:42px!important;font-size:20px!important;line-height:26px!important;border-radius:12px!important}}
 .otp-panel{{padding:20px 10px!important}}.box-padding{{padding:16px!important}}
}}
@media (prefers-color-scheme:dark) {{
 .outer,.canvas{{background:#111827!important}}.card,.main{{background:#1e293b!important;color:#f8fafc!important}}
 .primary,.headline{{color:#f8fafc!important}}.muted{{color:#cbd5e1!important}}.panel,.footer{{background:#263449!important;border-color:#475569!important}}.step{{border-color:#475569!important}}
 .otp-digit{{background:#f8fafc!important}}.danger-panel{{background:#54282b!important;border-color:#fca5a5!important}}.danger-text{{color:#fecaca!important}}
}}
</style></head><body class="canvas" style="margin:0;padding:0;background:#f1f5f9;color:{INK};font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:22px;-webkit-text-size-adjust:100%;-ms-text-size-adjust:100%;">
<div style="display:none;max-height:0;max-width:0;overflow:hidden;mso-hide:all;opacity:0;">{escape(preheader)}</div>
<table role="presentation" class="canvas" width="100%" cellspacing="0" cellpadding="0" style="background:#f1f5f9;"><tr><td class="outer" align="center" style="padding:12px 8px;">
<!--[if mso]><table role="presentation" width="600" align="center"><tr><td><![endif]-->
<table role="presentation" class="card" width="100%" cellspacing="0" cellpadding="0" style="width:100%;max-width:600px;background:#ffffff;border:1px solid {BORDER};border-radius:24px;">
<tr><td class="banner" bgcolor="{INK}" style="padding:18px 22px;background:{INK};border-radius:23px 23px 0 0;border-bottom:1px solid #2D3339;color:#ffffff;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="table-layout:auto;"><tr><td class="brand-cell" colspan="2" valign="middle" style="padding:0 0 11px;">
{brand}
</td></tr><tr><td class="subtitle-cell" valign="middle" style="color:#B8C0CC;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:18px;padding:0 8px 0 0;word-wrap:break-word;">{escape(subtitle)}</td>
<td class="badge-cell" width="1%" align="right" valign="middle" nowrap="nowrap" style="white-space:nowrap;">
<span style="display:inline-block;padding:4px 9px;background:{badge_bg};color:{badge_color};border:1px solid {badge_border};border-radius:999px;font-family:Arial,Helvetica,sans-serif;font-size:11px;line-height:16px;font-weight:600;text-align:center;white-space:nowrap;">{escape(badge).replace(' ', '&nbsp;')}</span>
</td></tr></table></td></tr>
<tr><td class="main" style="padding:24px 22px;color:{INK};background:#ffffff;">{synthetic_note}{body}</td></tr>
<tr><td class="footer" style="padding:14px 22px;background:{CANVAS};border-top:1px solid {BORDER};border-radius:0 0 23px 23px;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr>
<td class="foot-cell muted" style="color:{MUTED};font-size:13px;line-height:20px;">{footer}</td>
<td class="foot-cell footer-right muted" align="right" style="color:{MUTED};font-family:{MONO};font-size:12px;line-height:18px;">{footer_right}</td>
</tr></table></td></tr></table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr></table></body></html>'''
    return EmailContent(subject, text, html)
