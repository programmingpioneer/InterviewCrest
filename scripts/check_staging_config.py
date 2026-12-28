"""Offline staging preflight: validate settings, never open a connection."""
import os
from app.core.staging import load_staging_settings, prepare_staging_database


def main() -> int:
    try:
        config = load_staging_settings(os.environ)
        engine = prepare_staging_database(config)
        engine.dispose()
    except ValueError as exc:
        # Both adapter functions expose only fixed redacted diagnostic messages.
        print(f"Staging configuration blocked: {exc}")
        return 1
    print("PASS: staging configuration only; zero live connections. Release HOLD.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
