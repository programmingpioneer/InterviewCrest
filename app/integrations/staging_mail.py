"""Isolated Brevo transactional transport, never enabled by the local app."""
import re
from urllib.parse import urlsplit
from app.integrations.email_templates import render_email
import httpx
from email_validator import validate_email, EmailNotValidError


class MailDeliveryError(RuntimeError):
    def __init__(self, message="Email delivery unavailable", *, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def _email(value):
    try:
        return validate_email(value, check_deliverability=False).normalized.casefold()
    except EmailNotValidError:
        raise MailDeliveryError("Invalid email configuration") from None


class BrevoStagingMailer:
    """One authorized recipient per request; caller provides durable job ID.

    API acceptance is not inbox delivery. No automatic retry or application wiring.
    """
    _endpoint = "https://api.brevo.com/v3/smtp/email"

    def __init__(self, key, sender, base_url, allowed_recipients, *, client=None, allow_local_staging_workspace=False, open_registration=False):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
            raise MailDeliveryError("Invalid email configuration")
        parsed = urlsplit(base_url)
        from app.core.staging import local_staging_workspace_allowed
        local_workspace=allow_local_staging_workspace is True and local_staging_workspace_allowed(base_url)
        if allow_local_staging_workspace and not local_workspace:
            raise MailDeliveryError("Invalid local staging origin")
        if ((parsed.scheme != "https" and not local_workspace) or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.path not in ("","/")
                or parsed.query or parsed.fragment):
            raise MailDeliveryError("Invalid staging origin")
        self._key = key
        self._sender = _email(sender)
        self._base = base_url.rstrip("/")
        self._allowed = frozenset(_email(v) for v in allowed_recipients)
        if type(open_registration) is not bool or (open_registration and self._allowed) or (not open_registration and not self._allowed):
            raise MailDeliveryError("Choose one explicit transactional recipient policy")
        self._open_registration=open_registration
        self._client = client

    def send(self, purpose, recipient, value, job_id, *, synthetic=False, preview_only=False):
        recipient = _email(recipient)
        if not self._open_registration and recipient not in self._allowed:
            raise MailDeliveryError("Recipient is not approved for staging")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", job_id):
            raise MailDeliveryError("Invalid mail job identifier")
        try:
            content = render_email(purpose, value, self._base, synthetic=synthetic, preview_only=preview_only)
        except ValueError as exc:
            raise MailDeliveryError(str(exc)) from None
        payload = {
            "sender":{"name":"InterviewCrest","email":self._sender},
            "to":[{"email":recipient}], "subject":content.subject, "textContent":content.text,
            "htmlContent":content.html,
            "headers":{"IdempotencyKey":job_id},
        }
        try:
            if self._client is None:
                with httpx.Client(timeout=10, follow_redirects=False) as client:
                    response = client.post(self._endpoint, headers={"api-key":self._key},
                                           json=payload)
            else:
                response = self._client.post(self._endpoint, headers={"api-key":self._key},
                                             json=payload,timeout=10,follow_redirects=False)
        except httpx.HTTPError:
            raise MailDeliveryError(retryable=True) from None
        if response.status_code != 201:
            retry = response.status_code in (408,429) or 500 <= response.status_code < 600
            raise MailDeliveryError(retryable=retry)
        try:
            message_id = response.json()["messageId"]
            if not isinstance(message_id,str) or not message_id or len(message_id)>512:
                raise ValueError()
        except (KeyError,TypeError,ValueError):
            raise MailDeliveryError("Unconfirmed provider response",retryable=True) from None
        return message_id
