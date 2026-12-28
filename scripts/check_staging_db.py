"""Optional live, read-only TiDB readiness check. Explicit staging only."""
import os
from app.core.staging_db import (StagingDatabaseError, prepare_runtime_engine,
                                 verify_staging_database, hosted_target)


def main():
    engine = None
    try:
        if os.environ.get("IC_ENV") != "staging":
            raise StagingDatabaseError("IC_ENV: explicit staging required")
        url = os.environ.get("IC_DATABASE_URL")
        if not url:
            raise StagingDatabaseError("IC_DATABASE_URL: dedicated runtime credentials required")
        if not os.environ.get("IC_DATABASE_CA_FILE"):
            raise StagingDatabaseError("IC_DATABASE_CA_FILE: trusted CA bundle required")
        target=hosted_target(os.environ)
        engine = prepare_runtime_engine(url, os.environ["IC_DATABASE_CA_FILE"],target)
        result = verify_staging_database(engine,target)
    except StagingDatabaseError as exc:
        print(f"TiDB staging blocked: {exc}")
        return 1
    finally:
        if engine is not None:
            engine.dispose()
    print(f"PASS: verified TLS, least-privilege grants, revision {result['revision']}, "
          f"{result['tables']} tables and {result['checks']} checks. Read-only; release HOLD.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
