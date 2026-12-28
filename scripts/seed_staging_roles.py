"""Explicit catalog seed for approved dedicated staging only; not a startup action."""
import argparse
import os
from sqlalchemy import select
from app.core.staging_db import prepare_runtime_engine, verify_staging_database, hosted_target
from app.db.session import build_session_factory
from app.db.models import Category
from app.modules.interviews.guest_content import GUEST_ROLE_NAMES

def seed_roles(factory):
    with factory.begin() as db:
        existing={r.slug:r.name for r in db.scalars(
            select(Category).where(Category.slug.in_(GUEST_ROLE_NAMES))).all()}
        if any(existing[slug]!=GUEST_ROLE_NAMES[slug] for slug in existing):
            raise ValueError("Unexpected existing staging role names; stopped without changes.")
        missing={slug:name for slug,name in GUEST_ROLE_NAMES.items() if slug not in existing}
        db.add_all(Category(slug=slug,name=name) for slug,name in missing.items())
        return len(missing)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--approve-staging",action="store_true")
    args=parser.parse_args()
    if not args.approve_staging or os.environ.get("IC_ENV")!="staging":
        print("Blocked: explicit staging seed approval required.");return 1
    engine=None
    try:
        target=hosted_target(os.environ)
        engine=prepare_runtime_engine(os.environ.get("IC_DATABASE_URL",""),os.environ.get("IC_DATABASE_CA_FILE",""),target)
        verify_staging_database(engine,target)
        count=seed_roles(build_session_factory(engine))
        print(f"Staging role catalog seeded: {count} missing roles inserted. Release HOLD.")
        return 0
    except Exception:
        print("Staging seed unavailable; no automatic retry.")
        return 1
    finally:
        if engine is not None:engine.dispose()

if __name__=="__main__":
    raise SystemExit(main())
