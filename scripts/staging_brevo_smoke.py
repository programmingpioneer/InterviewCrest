"""One owner-approved synthetic OTP email. No account, no real OTP challenge."""
import json
import secrets
from pathlib import Path
import tempfile
from uuid import uuid4
from app.integrations.staging_mail import BrevoStagingMailer, MailDeliveryError

SENDER="interviewcrest@programmingpioneer.com"
RECIPIENT="7t7sufyan@gmail.com"
RESULT=Path(tempfile.gettempdir())/"ic-staging-brevo-smoke-result.json"


def send_single_test(key,*,client=None):
    transport=BrevoStagingMailer(key,SENDER,"https://staging.example.invalid",
                                [RECIPIENT],client=client)
    code=f"{secrets.randbelow(1000000):06d}"
    return transport.send("verification",RECIPIENT,code,uuid4().hex,synthetic=True)


def main():
    import tkinter as tk
    from tkinter import simpledialog,messagebox
    root=tk.Tk();root.withdraw();root.attributes("-topmost",True)
    def report(status,**extra):
        RESULT.write_text(json.dumps({"status":status,**extra}),encoding="utf-8")
    if RESULT.exists():
        prior=json.loads(RESULT.read_text(encoding="utf-8"))
        if prior.get("status") in ("sending","accepted","unconfirmed"):
            messagebox.showinfo("InterviewCrest Brevo","A test email already attempted; no automatic second send.",parent=root)
            root.destroy();return
    report("waiting_for_key")
    key=simpledialog.askstring("InterviewCrest Brevo | staging",
        "Paste the NEW InterviewCrest Brevo API key. It will not be saved or displayed.",show="*",parent=root)
    if not key:
        report("cancelled");root.destroy();return
    try:
        if not messagebox.askyesno("Send one synthetic OTP",
            f"Send ONE test email from {SENDER} to {RECIPIENT}? This code cannot verify a real account.",parent=root):
            report("cancelled");return
        # Mark before network to guard against ambiguous delivery and repeat sends.
        report("sending")
        message_id=send_single_test(key)
        from hashlib import sha256
        report("accepted",provider_message_id_hash=sha256(message_id.encode()).hexdigest())
        messagebox.showinfo("InterviewCrest Brevo","Brevo accepted the one test email. Check your inbox or spam; delivery is not yet confirmed. No key stored.",parent=root)
    except MailDeliveryError as exc:
        report("unconfirmed",retryable=exc.retryable)
        messagebox.showerror("InterviewCrest Brevo","Email acceptance not confirmed. No automatic retry or key storage.",parent=root)
    except Exception:
        report("unconfirmed")
        messagebox.showerror("InterviewCrest Brevo","Email acceptance not confirmed. No automatic retry.",parent=root)
    finally:
        key=None;root.destroy()


if __name__=="__main__":
    main()
