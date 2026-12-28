"""Owner-run public HTTPS probe only; no credentials, mutations or Render management API."""
import argparse
import httpx

ORIGIN = "https://interviewcrest-staging.onrender.com"
HSTS = "max-age=300"

def check(client, beta_configured=False):
    results = {}
    def get(path):
        return client.get(ORIGIN+path)
    try:
        home=get("/")
        results["home_https"]=home.status_code==200 and home.headers.get("strict-transport-security")==HSTS
        results["security_headers"]=all(home.headers.get(k) for k in ("content-security-policy","x-content-type-options","referrer-policy","permissions-policy"))
        ready=get("/readyz")
        results["readyz"]=ready.status_code==200 and ready.headers.get("strict-transport-security")==HSTS and ready.json().get("status")=="ready" and ready.json().get("database") is True
        cap=get("/api/v1/voice/capabilities")
        results["voice_flags_off"]=cap.status_code==200 and cap.headers.get("strict-transport-security")==HSTS and all(cap.json().get(k) is False for k in ("enabled","stt_ready","tts_ready"))
        beta=get("/beta-access")
        results["beta_access"]=beta.status_code==(200 if beta_configured else 404)
        if beta_configured:
            results["beta_capability_reason"]=cap.json().get("fallback_reason")=="beta_access_required"
        plain=client.get(ORIGIN.replace("https:","http:")+"/")
        results["https_redirect"]=plain.status_code in (301,302,307,308) and plain.headers.get("location","")==ORIGIN+"/" and not plain.headers.get("strict-transport-security")
        rejected=client.get(ORIGIN+"/",headers={"Host":"untrusted.example.invalid"})
        results["invalid_host"]=rejected.status_code==403
    except (httpx.HTTPError,ValueError,TypeError,AttributeError):
        results["response_available"]=False
    return results

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-beta-configured",action="store_true")
    args=parser.parse_args()
    with httpx.Client(timeout=90,follow_redirects=False,trust_env=False) as client:
        results=check(client,args.expect_beta_configured)
    for key,value in results.items():
        print(("PASS" if value else "FAIL")+" "+key)
    return 0 if results and all(results.values()) else 1

if __name__=="__main__":
    raise SystemExit(main())
