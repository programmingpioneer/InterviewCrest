"""Offline combined configuration check, or explicit read-only provider verification."""
import argparse
import os
from app.staging_runtime import prepare_runtime, verify_runtime, RuntimeConfigError

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--verify",action="store_true",help="Connect only to dedicated staging TiDB and R2")
    args=parser.parse_args()
    runtime=None
    try:
        runtime=prepare_runtime(os.environ)
        if args.verify:
            result=verify_runtime(runtime)
            print("PASS: dedicated TiDB verified at revision",result["revision"],
                "with",result["tables"],"tables and",result["checks"],"checks; R2 bucket accessible.")
            print("Brevo configured, inbox delivery separately unverified. Release HOLD.")
        else:
            print("PASS: adapters constructed; no connections or messages. Release HOLD.")
        return 0
    except RuntimeConfigError as exc:
        print(str(exc))
        return 1
    finally:
        if runtime is not None:runtime.close()

if __name__=="__main__":
    raise SystemExit(main())
