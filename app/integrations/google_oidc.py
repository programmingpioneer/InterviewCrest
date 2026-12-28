"""Google OpenID Connect code flow; no token or credential persistence."""
from dataclasses import dataclass,field
from urllib.parse import urlencode,urlsplit
import re,hashlib,base64,hmac,time
import httpx,jwt
from email_validator import validate_email
from jwt import PyJWK

AUTH="https://accounts.google.com/o/oauth2/v2/auth"
TOKEN="https://oauth2.googleapis.com/token"
JWKS="https://www.googleapis.com/oauth2/v3/certs"

class GoogleOAuthError(RuntimeError):
    pass

@dataclass(frozen=True)
class GoogleIdentity:
    subject:str
    email:str
    name:str
    picture:str | None=field(default=None,repr=False)


def safe_google_picture(value):
    if not isinstance(value,str) or not 1<=len(value)<=2048 or any(c.isspace() or ord(c)<32 for c in value):return None
    try:
        url=urlsplit(value)
        if (url.scheme!="https" or url.hostname not in {"lh3.googleusercontent.com","lh4.googleusercontent.com","lh5.googleusercontent.com","lh6.googleusercontent.com"}
            or url.username is not None or url.password is not None or url.port not in (None,443)
            or not url.path.startswith("/") or url.fragment):return None
    except ValueError:return None
    return value


def fetch_google_avatar(picture,client):
    """Only a verified Google-hosted photo. No redirects, credentials or large responses."""
    picture=safe_google_picture(picture)
    if not picture:return None
    limit=1024*1024
    deadline=time.monotonic()+5
    try:
        with client.stream("GET",picture,headers={"Accept":"image/jpeg,image/png,image/webp","Accept-Encoding":"identity"},timeout=3,follow_redirects=False) as response:
            if response.status_code!=200 or response.headers.get("content-type","").split(";",1)[0].strip().lower() not in {"image/jpeg","image/png","image/webp"}:
                return None
            size=response.headers.get("content-length")
            if size is not None and not 1<=int(size)<=limit:return None
            data=bytearray()
            for chunk in response.iter_raw():
                if time.monotonic()>deadline or len(data)+len(chunk)>limit:return None
                data.extend(chunk)
            if data:
                from app.modules.auth.workspace_router import encode_photo
                return encode_photo(bytes(data),"avatar")
    except (httpx.HTTPError,ValueError):return None
    except Exception:
        # Photo is optional; malformed image or unavailable encoder must not fail sign-in.
        return None
    return None


class GoogleOIDC:
    def __init__(self,client_id,client_secret,base_url,*,client=None):
        parsed=urlsplit(base_url)
        if (not re.fullmatch(r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com",client_id)
            or not client_secret or any(ord(c)<33 or ord(c)>126 for c in client_secret)
            or not (parsed.scheme=="https" or (parsed.scheme=="http" and parsed.hostname=="localhost"))
            or not parsed.hostname or parsed.username is not None or parsed.password is not None
            or parsed.path not in ("","/") or parsed.query or parsed.fragment):
            raise GoogleOAuthError("Invalid Google OAuth configuration")
        self._client_id=client_id;self._client_secret=client_secret;self._client=client
        self.redirect_uri=base_url.rstrip("/")+"/api/v1/auth/google/callback"

    def authorization_url(self,state,nonce,verifier):
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
        return AUTH+"?"+urlencode({"client_id":self._client_id,"redirect_uri":self.redirect_uri,
            "response_type":"code","scope":"openid email profile","state":state,"nonce":nonce,
            "code_challenge":challenge,"code_challenge_method":"S256","access_type":"online"})

    def exchange(self,code,verifier,nonce):
        if not isinstance(code,str) or not 1<=len(code)<=2048:
            raise GoogleOAuthError("Google sign-in could not be verified")
        try:
            if self._client is not None:return self._exchange(self._client,code,verifier,nonce)
            with httpx.Client(timeout=10,follow_redirects=False) as client:
                return self._exchange(client,code,verifier,nonce)
        except (httpx.HTTPError,jwt.PyJWTError,ValueError,TypeError,KeyError,AttributeError,ImportError) as exc:
            raise GoogleOAuthError("Google sign-in could not be verified") from None

    def fetch_avatar(self,picture):
        if self._client is not None:return fetch_google_avatar(picture,self._client)
        with httpx.Client(timeout=3,follow_redirects=False,trust_env=False) as client:
            return fetch_google_avatar(picture,client)

    def _exchange(self,client,code,verifier,nonce):
        tokens=client.post(TOKEN,data={"code":code,"client_id":self._client_id,
            "client_secret":self._client_secret,"redirect_uri":self.redirect_uri,
            "grant_type":"authorization_code","code_verifier":verifier},timeout=10,follow_redirects=False)
        tokens.raise_for_status()
        signed=tokens.json()["id_token"]
        if not isinstance(signed,str) or len(signed)>16000:raise ValueError()
        header=jwt.get_unverified_header(signed)
        if header.get("alg")!="RS256" or not isinstance(header.get("kid"),str):raise ValueError()
        keys=client.get(JWKS,timeout=10,follow_redirects=False);keys.raise_for_status()
        matches=[k for k in keys.json()["keys"] if k.get("kid")==header["kid"]
                 and k.get("kty")=="RSA" and k.get("alg","RS256")=="RS256" and k.get("use","sig")=="sig"]
        if len(matches)!=1:raise ValueError()
        claims=jwt.decode(signed,PyJWK.from_dict(matches[0],algorithm="RS256").key,algorithms=["RS256"],
            audience=self._client_id,issuer=["https://accounts.google.com","accounts.google.com"],
            options={"require":["iss","aud","sub","exp","iat","nonce","email","email_verified"]})
        if (claims.get("azp",self._client_id)!=self._client_id
            or (isinstance(claims["aud"],list) and len(claims["aud"])>1 and claims.get("azp")!=self._client_id)
            or not isinstance(claims["nonce"],str) or not hmac.compare_digest(claims["nonce"],nonce)
            or claims["email_verified"] is not True):raise ValueError()
        sub=claims["sub"]
        if not isinstance(sub,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,255}",sub):raise ValueError()
        email=validate_email(claims["email"],check_deliverability=False).normalized.casefold()
        domain=email.rsplit("@",1)[1]
        # Google is authoritative for Gmail and verified Workspace hosted domains.
        # External mailbox providers require an independent email verification flow.
        if domain!="gmail.com" and claims.get("hd")!=domain:raise ValueError()
        name=claims.get("name")
        if not isinstance(name,str):name="Candidate"
        name="".join(c for c in name if ord(c)>=32 and ord(c)!=127).strip()[:120]
        return GoogleIdentity(sub,email,name if len(name)>=2 else "Candidate",safe_google_picture(claims.get("picture")))
