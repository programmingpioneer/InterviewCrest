"""Reusable Windows Generic Credential -> current-process environment pattern.

Copy into a NEW project launcher. This module is not used by InterviewCrest.
No credential is read on import or direct execution. No files, network or CredWrite calls.
"""
from dataclasses import dataclass
import json
import os
import re

class CredentialUnavailable(RuntimeError):
    pass

@dataclass(frozen=True)
class Service:
    name: str
    fields: dict[str,str] | None = None  # JSON field -> environment variable
    plain_env: str | None = None        # Single text secret -> environment variable

def _read_windows(target):
    """Read a Generic entry only. Never enumerate, print or write values."""
    if os.name!="nt":
        raise CredentialUnavailable("Windows credential store unavailable")
    import ctypes
    from ctypes import wintypes as w
    class Credential(ctypes.Structure):
        _fields_=[("Flags",w.DWORD),("Type",w.DWORD),("TargetName",w.LPWSTR),
            ("Comment",w.LPWSTR),("LastWritten",w.FILETIME),("CredentialBlobSize",w.DWORD),
            ("CredentialBlob",ctypes.POINTER(ctypes.c_ubyte)),("Persist",w.DWORD),
            ("AttributeCount",w.DWORD),("Attributes",ctypes.c_void_p),
            ("TargetAlias",w.LPWSTR),("UserName",w.LPWSTR)]
    api=ctypes.WinDLL("Advapi32",use_last_error=True)
    ptr=ctypes.POINTER(Credential)()
    api.CredReadW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.POINTER(type(ptr))]
    api.CredReadW.restype=w.BOOL
    api.CredFree.argtypes=[ctypes.c_void_p]
    api.CredFree.restype=None
    if not api.CredReadW(target,1,0,ctypes.byref(ptr)):
        raise CredentialUnavailable("Required Generic Credential unavailable")
    try:
        row=ptr.contents
        # GUI-entered Generic Password uses UTF-16LE for this pattern.
        if not row.CredentialBlob or not 0<row.CredentialBlobSize<=5120:
            raise CredentialUnavailable("Invalid Generic Credential")
        return ctypes.string_at(row.CredentialBlob,row.CredentialBlobSize).decode("utf-16-le").rstrip("\x00")
    except (UnicodeError,ValueError):
        raise CredentialUnavailable("Invalid Generic Credential") from None
    finally:
        api.CredFree(ptr)

def _label(value):
    # Labels are project/service identifiers, not credential data.
    if not isinstance(value,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}",value):
        raise CredentialUnavailable("Invalid project or service identifier")
    return value

def _env_name(value):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,95}",value):
        raise CredentialUnavailable("Invalid environment variable name")
    return value

def load_credentials(project,services,*,env=None,reader=None):
    """Load all required entries first, then inject atomically into this process.

    env/reader parameters exist for fake-fixture tests; normal owner launch uses
    os.environ and the read-only Win32 reader. Never returns actual values.
    Existing env entries are not silently overwritten.
    """
    project=_label(project)
    env=os.environ if env is None else env
    reader=_read_windows if reader is None else reader
    pending={}
    targets=[]
    current=None
    try:
        for service in services:
            current=project+":"+_label(service.name)
            if current in targets or bool(service.fields)==bool(service.plain_env):
                raise CredentialUnavailable("Invalid credential mapping")
            if service.plain_env:
                mapping={_env_name(service.plain_env):None}
            else:
                mapping={_env_name(var):field for field,var in service.fields.items()}
                if not mapping or len(mapping)!=len(service.fields):
                    raise CredentialUnavailable("Invalid field mapping")
            if any(k in pending or k in env for k in mapping):
                raise CredentialUnavailable("Environment variable collision")
            raw=reader(current)
            if not isinstance(raw,str) or not raw:
                raise CredentialUnavailable("Missing credential")
            data=json.loads(raw) if service.fields else None
            if service.fields and (not isinstance(data,dict) or set(data)!=set(service.fields)):
                raise CredentialUnavailable("Invalid credential fields")
            for var,field in mapping.items():
                value=raw if field is None else data[field]
                if not isinstance(value,str) or not value or any(ord(ch)<32 for ch in value):
                    raise CredentialUnavailable("Invalid credential value")
                pending[var]=value
            targets.append(current)
        if not targets:
            raise CredentialUnavailable("No required services configured")
    except Exception:
        # No underlying error, JSON fragment or secret content escapes.
        raise CredentialUnavailable("Required credential missing or invalid: "+(current or project)) from None
    env.update(pending)
    for target in targets:
        print(target+" loaded into current process")
    return tuple(targets)

# Example mapping only; no secret values. Copy and adapt to the project.
EXAMPLE_SERVICES=(
    Service("TiDB-Staging",fields={"database_url":"MYAPP_DATABASE_URL"}),
    Service("R2-Staging",fields={"access_key_id":"MYAPP_R2_ACCESS_KEY_ID","secret_access_key":"MYAPP_R2_SECRET_ACCESS_KEY"}),
    Service("Brevo-Staging",plain_env="MYAPP_BREVO_API_KEY"),
    Service("Signing-Staging",plain_env="MYAPP_SECRET_KEY"),
)

if __name__=="__main__":
    print("Template only. Import load_credentials in your own project launcher. No credentials accessed.")
