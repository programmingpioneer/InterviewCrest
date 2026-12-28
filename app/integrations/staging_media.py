"""Private, versioned profile media through an injected S3-compatible client.

Transport boundary only. Ownership and pointer transactions stay in the application;
no R2 client, credential lookup, public URL or live operation on import.
"""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import re
from uuid import uuid4
from PIL import Image

MAX_BYTES = 512 * 1024


class MediaError(RuntimeError):
    pass


@dataclass(frozen=True)
class MediaRef:
    key: str
    size: int
    checksum: str


def _scope(owner, kind):
    if not re.fullmatch(r"[0-9a-f]{32}", owner) or kind not in ("avatar","cover"):
        raise MediaError("Invalid media owner or kind")
    return f"profile/{owner}/{kind}/"


def _check_ref(owner, kind, ref):
    prefix = _scope(owner, kind)
    if (not isinstance(ref,MediaRef) or not ref.key.startswith(prefix)
            or not re.fullmatch(r"[0-9a-f]{32}\.webp",ref.key[len(prefix):])
            or not 1 <= ref.size <= MAX_BYTES
            or not re.fullmatch(r"[0-9a-f]{64}",ref.checksum)):
        raise MediaError("Media is not available")


class StagingMediaStore:
    def __init__(self, client, bucket):
        if not isinstance(bucket,str) or not re.fullmatch(r"interviewcrest-staging-media(?:-[a-z0-9]+)*",bucket):
            raise MediaError("Only the dedicated staging bucket is allowed")
        self._client = client
        self._bucket = bucket

    def put(self, owner, kind, data, *, ref=None):
        prefix = _scope(owner, kind)
        if not isinstance(data,bytes) or not 1 <= len(data) <= MAX_BYTES:
            raise MediaError("Invalid optimized image")
        try:
            with Image.open(BytesIO(data)) as img:
                w,h = (512,512) if kind=="avatar" else (1600,650)
                if (img.format!="WEBP" or img.width>w or img.height>h
                        or getattr(img,"n_frames",1)!=1 or img.info.get("exif")):
                    raise ValueError()
                img.load()
        except (OSError,ValueError,Image.DecompressionBombError):
            raise MediaError("Invalid optimized image") from None
        checksum=sha256(data).hexdigest()
        if ref is None:
            ref=MediaRef(prefix+uuid4().hex+".webp",len(data),checksum)
        _check_ref(owner,kind,ref)
        if ref.size!=len(data) or ref.checksum!=checksum:
            raise MediaError("Invalid optimized image reference")
        try:
            self._client.put_object(Bucket=self._bucket,Key=ref.key,Body=data,
                ContentType="image/webp",CacheControl="private, no-store",
                Metadata={"sha256":ref.checksum})
        except Exception:
            raise MediaError("Media upload unavailable") from None
        return ref

    def get(self, owner, kind, ref):
        _check_ref(owner,kind,ref)
        body = None
        try:
            obj = self._client.get_object(Bucket=self._bucket,Key=ref.key)
            body = obj["Body"]
            if obj["ContentLength"] != ref.size or obj["ContentType"] != "image/webp":
                raise ValueError()
            data=body.read(MAX_BYTES+1)
            if len(data)!=ref.size or sha256(data).hexdigest()!=ref.checksum:
                raise ValueError()
            return data
        except Exception:
            raise MediaError("Media is not available") from None
        finally:
            if body is not None:
                try:
                    body.close()
                except Exception:
                    pass

    def delete(self, owner, kind, ref):
        _check_ref(owner,kind,ref)
        try:
            self._client.delete_object(Bucket=self._bucket,Key=ref.key)
        except Exception:
            raise MediaError("Media removal unavailable") from None
