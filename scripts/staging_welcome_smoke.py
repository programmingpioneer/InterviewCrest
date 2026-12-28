"""One explicitly approved synthetic welcome email; no account changes."""
import json
from pathlib import Path
from tempfile import gettempdir
from uuid import uuid4
from hashlib import sha256
from app.integrations.staging_mail import BrevoStagingMailer,MailDeliveryError

SENDER="interviewcrest@programmingpioneer.com"
RECIPIENT="7t7sufyan@gmail.com"
RESULT=Path(gettempdir())/"ic-staging-welcome-smoke-result.json"


def send_single_welcome(key,*,client=None):
    transport=BrevoStagingMailer(key,SENDER,"https://staging.example.invalid",
                                [RECIPIENT],client=client)
    return transport.send("welcome",RECIPIENT,"",uuid4().hex,synthetic=True,preview_only=True)


def main():
    import tkinter as tk
    from tkinter import simpledialog,messagebox
    root=tk.Tk();root.withdraw();root.attributes("-topmost",True)
    def report(status,**extra):
        RESULT.write_text(json.dumps({"status":status,**extra}),encoding="utf-8")
    if RESULT.exists():
        prior=json.loads(RESULT.read_text(encoding="utf-8"))
        if prior.get("status") in ("sending","accepted","unconfirmed"):
            messagebox.showinfo("InterviewCrest Welcome","A welcome test already attempted; no automatic repeat.",parent=root)
            root.destroy();return
    report("waiting_for_key")
    key=simpledialog.askstring("InterviewCrest | Welcome email test",
        "Paste InterviewCrest staging Brevo API key. It will not be saved or displayed.",show="*",parent=root)
    if not key:
        report("cancelled");root.destroy();return
    try:
        if not messagebox.askyesno("Send one Welcome test",
            f"Send ONE synthetic Welcome to InterviewCrest email from {SENDER} to {RECIPIENT}? No real account email; button is visual only.",parent=root):
            report("cancelled");return
        report("sending")
        receipt=send_single_welcome(key)
        report("accepted",provider_message_id_hash=sha256(receipt.encode()).hexdigest())
        messagebox.showinfo("InterviewCrest Welcome","Brevo accepted the one test email. Check your inbox. The test uses a text brand mark. The live logo URL requires hosting.",parent=root)
    except MailDeliveryError as exc:
        report("unconfirmed",retryable=exc.retryable)
        messagebox.showerror("InterviewCrest Welcome","Email acceptance not confirmed; no automatic retry.",parent=root)
    except Exception:
        report("unconfirmed")
        messagebox.showerror("InterviewCrest Welcome","Email acceptance not confirmed; no automatic retry.",parent=root)
    finally:
        key=None;root.destroy()


if __name__=="__main__":main()
