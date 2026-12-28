"""Protected local staging-provider setup; no plaintext configuration or remote deployment."""
import json
import re
import tempfile
from hashlib import sha256
from pathlib import Path
from scripts.staging_db_advance import _winapi
from scripts.staging_r2_smoke import smoke_test,BUCKET,ENDPOINT
from scripts.staging_brevo_smoke import send_single_test,SENDER,RECIPIENT

RESULT=Path(tempfile.gettempdir())/"ic-staging-provider-keys-status.json"
TARGETS={"r2":"InterviewCrest/staging/R2/media","brevo":"InterviewCrest/staging/Brevo/transactional","runtime":"InterviewCrest/staging/runtime-secret"}

class SetupError(RuntimeError):
    pass

def read_protected(kind):
    target=TARGETS[kind]
    c,Credential,api=_winapi()
    ptr=c.POINTER(Credential)()
    if not api.CredReadW(target,1,0,c.byref(ptr)):
        if c.get_last_error()==1168:return None
        raise SetupError("Protected credential store unavailable")
    try:
        row=ptr.contents
        if row.UserName!="InterviewCrest-staging-"+kind:
            raise SetupError("Protected credential identity differs")
        return json.loads(c.string_at(row.CredentialBlob,row.CredentialBlobSize).decode("utf-16-le"))
    finally:api.CredFree(ptr)

def save_protected(kind,value):
    if read_protected(kind) is not None:raise SetupError("Protected credential already exists; no automatic overwrite")
    c,Credential,api=_winapi()
    data=json.dumps(value,separators=(",",":")).encode("utf-16-le")
    blob=(c.c_ubyte*len(data)).from_buffer_copy(data)
    row=Credential(Type=1,TargetName=TARGETS[kind],Comment="Dedicated InterviewCrest staging "+kind,
        CredentialBlobSize=len(data),CredentialBlob=blob,Persist=2,UserName="InterviewCrest-staging-"+kind)
    try:
        if not api.CredWriteW(c.byref(row),0):raise SetupError("Protected credential write failed")
        if read_protected(kind)!=value:raise SetupError("Protected credential readback failed")
    finally:c.memset(blob,0,len(data))

def r2_client(access,secret,*,endpoint=ENDPOINT):
    if not re.fullmatch(r'https://[0-9a-f]{32}\.r2\.cloudflarestorage\.com',endpoint):raise SetupError('Invalid staging R2 endpoint')
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}",access) or not re.fullmatch(r"[A-Za-z0-9_+/=-]{24,256}",secret):
        raise SetupError("Invalid R2 credential format")
    import boto3
    from botocore.config import Config
    return boto3.client("s3",endpoint_url=endpoint,region_name="auto",
        aws_access_key_id=access,aws_secret_access_key=secret,verify=True,
        config=Config(signature_version="s3v4",connect_timeout=10,read_timeout=15,
            retries={"max_attempts":1,"mode":"standard"},s3={"addressing_style":"path"},
            request_checksum_calculation="when_required",response_checksum_validation="when_required"))

def sender_status(key):
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,256}",key):raise SetupError("Invalid Brevo credential format")
    import httpx
    try:
        with httpx.Client(timeout=10,follow_redirects=False) as client:
            res=client.get("https://api.brevo.com/v3/senders",headers={"api-key":key})
        if res.status_code in (401,403):return "read_denied"
        if res.status_code!=200:return "unavailable"
        if any(r.get("email","").casefold()==SENDER.casefold() and r.get("active") is True
               for r in res.json().get("senders",[])):return "verified"
        return "sender_unverified"
    except Exception:return "unavailable"

def main():
    import tkinter as tk
    from tkinter import simpledialog,messagebox
    root=tk.Tk();root.withdraw();root.attributes("-topmost",True)
    state={}
    if RESULT.exists():
        try:prior=json.loads(RESULT.read_text(encoding="utf-8"))
        except (OSError,ValueError):prior={}
        if prior.get("brevo_attempted") and read_protected("brevo") is None:
            messagebox.showerror("InterviewCrest staging","A test email was already attempted without a confirmed saved key. Stop for manual review; no automatic resend.",parent=root)
            root.destroy();return
    def report(phase,**extra):
        state.update(phase=phase,**extra)
        RESULT.write_text(json.dumps(state),encoding="utf-8")
    def ask(title,prompt):
        return simpledialog.askstring(title,prompt,show="*",parent=root)
    try:
        if read_protected("r2") is None:
            report("waiting_r2_access")
            access=ask("InterviewCrest private R2","Paste R2 Access Key ID for the existing interviewcrest-staging-media bucket.")
            if not access:report("cancelled_r2");return
            report("waiting_r2_secret")
            secret=ask("InterviewCrest private R2","Paste the matching R2 Secret Access Key. It will remain protected in Windows Credential Manager after verification.")
            if not secret:report("cancelled_r2");return
            report("verifying_r2")
            client=r2_client(access,secret)
            try:check=smoke_test(client)
            finally:client.close()
            save_protected("r2",{"access":access,"secret":secret})
            access=secret=None
            report("r2_verified",r2="verified_and_protected",r2_bytes=check["bytes"],r2_deleted=check["deleted"])
        else:
            report("r2_already_saved",r2="protected_existing")
        if read_protected("brevo") is None:
            report("waiting_brevo_key")
            key=ask("InterviewCrest Brevo | staging","Paste dedicated InterviewCrest transactional email API key. Do not use a DocoDive key.")
            if not key:report("cancelled_brevo");return
            report("verifying_brevo")
            verification=sender_status(key)
            if verification=="sender_unverified":raise SetupError("Dedicated sender not verified")
            if verification=="unavailable":raise SetupError("Brevo read-only verification unavailable")
            # A send-restricted key may not have sender read access. An actual
            # synthetic send is optional and requires a separate owner click.
            report("waiting_brevo_test_approval",brevo_sender=verification)
            approve=messagebox.askyesno("Brevo one-email verification",
                f"Send ONE synthetic InterviewCrest OTP test to {RECIPIENT} from {SENDER}? Subject: InterviewCrest email verification. This preview code cannot verify a real account. No marketing email. Key will be stored securely only if Brevo accepts.",
                parent=root)
            if not approve:report("brevo_test_declined");return
            report("sending_one_brevo_test",brevo_attempted=True)
            receipt=send_single_test(key)
            save_protected("brevo",{"key":key})
            key=None
            report("complete",brevo="accepted_and_protected",provider_receipt=sha256(receipt.encode()).hexdigest())
        else:
            report("complete",brevo="protected_existing")
        messagebox.showinfo("InterviewCrest staging","Provider configuration saved in Windows Credential Manager. Check your inbox for the one synthetic test email if approved. Release HOLD.",parent=root)
    except Exception:
        # Never print provider errors or key values. No automatic resend.
        report("blocked")
        messagebox.showerror("InterviewCrest staging","Provider setup stopped safely. No automatic retries. The assistant will inspect the redacted status.",parent=root)
    finally:root.destroy()

if __name__=="__main__":main()
