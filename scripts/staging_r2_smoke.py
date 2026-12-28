"""One synthetic private R2 roundtrip, only in InterviewCrest staging."""
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import json
import tempfile
from PIL import Image
from app.integrations.staging_media import StagingMediaStore

BUCKET="interviewcrest-staging-media"
ENDPOINT="https://9102c684f78723bec389d86e8aaad0b9.r2.cloudflarestorage.com"
RESULT=Path(tempfile.gettempdir())/"ic-staging-r2-smoke-result.json"


class StagingR2Error(RuntimeError):
    pass


def smoke_test(client):
    store=StagingMediaStore(client,BUCKET)
    owner=uuid4().hex
    output=BytesIO()
    Image.new("RGB",(8,8),(37,99,235)).save(output,"WEBP")
    data=output.getvalue()
    ref=None
    try:
        client.head_bucket(Bucket=BUCKET)
        ref=store.put(owner,"avatar",data)
        if store.get(owner,"avatar",ref)!=data:
            raise StagingR2Error("Synthetic readback mismatch")
    except Exception:
        raise StagingR2Error("R2 connection or roundtrip failed; only synthetic staging object attempted") from None
    finally:
        if ref is not None:
            try:
                store.delete(owner,"avatar",ref)
                remaining=client.list_objects_v2(Bucket=BUCKET,Prefix=ref.key,MaxKeys=1)
                if remaining.get("KeyCount",1)!=0:
                    raise StagingR2Error("Synthetic object cleanup not verified")
            except Exception:
                raise StagingR2Error("Synthetic object cleanup not verified") from None
    return {"bytes":len(data),"deleted":True}


def main():
    import tkinter as tk
    from tkinter import simpledialog,messagebox
    import boto3
    from botocore.config import Config
    root=tk.Tk();root.withdraw();root.attributes("-topmost",True)
    def report(status,**extra):
        RESULT.write_text(json.dumps({"status":status,**extra}),encoding="utf-8")
    report("waiting_for_access_key")
    access=simpledialog.askstring("InterviewCrest R2 | staging","Paste the NEW scoped R2 Access Key ID. Do not use a DocoDive key.",show="*",parent=root)
    if not access:
        report("cancelled");root.destroy();return
    report("waiting_for_secret")
    secret=simpledialog.askstring("InterviewCrest R2 | staging","Paste the matching R2 Secret Access Key. It will not be stored.",show="*",parent=root)
    if not secret:
        report("cancelled");root.destroy();return
    client=None
    try:
        if not messagebox.askyesno("Test private R2","Run one tiny synthetic WebP upload, read and delete in interviewcrest-staging-media?",parent=root):
            report("cancelled");return
        client=boto3.client("s3",endpoint_url=ENDPOINT,region_name="auto",
            aws_access_key_id=access,aws_secret_access_key=secret,
            config=Config(signature_version="s3v4",connect_timeout=10,read_timeout=15,
                retries={"max_attempts":1,"mode":"standard"},
                s3={"addressing_style":"path"},
                request_checksum_calculation="when_required",response_checksum_validation="when_required"))
        access=secret=None
        report("testing")
        result=smoke_test(client)
        report("passed",**result)
        messagebox.showinfo("InterviewCrest R2","Private upload, exact readback and cleanup verified. No key stored.",parent=root)
    except StagingR2Error as exc:
        report("blocked",message=str(exc))
        messagebox.showerror("InterviewCrest R2","Test stopped. No key stored.",parent=root)
    except Exception as exc:
        report("failed",kind=type(exc).__name__)
        messagebox.showerror("InterviewCrest R2","Connection failed. No key stored.",parent=root)
    finally:
        if client is not None:client.close()
        root.destroy()


if __name__=="__main__":
    main()
