"""Development entry point. Use --offline for a seeded, disposable demo."""
import argparse
import asyncio
import os

import uvicorn
from pydantic import ValidationError
from pymongo.errors import PyMongoError

from app.config import PROJECT_ROOT, get_settings
from app.db import connect
from scripts.setup_local import initialize_env


async def database_available(settings):
    client = None
    try:
        client = connect(settings)
        await client[settings.mongodb_db].command("ping")
        return True
    except (PyMongoError, ValueError):
        return False
    finally:
        if client is not None:
            client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use mock Gemini and seeded in-memory MongoDB; changes reset at exit")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    os.chdir(PROJECT_ROOT)
    if initialize_env():
        print("Created/completed proptrust/.env with a private JWT secret.", flush=True)
    if args.offline:
        os.environ["GEMINI_MOCK"] = "true"
        os.environ["DEMO_AUTH_ENABLED"] = "true"
        os.environ["MEMORY_BACKEND"] = "local"
    try:
        settings = get_settings()
    except (ValidationError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            fields = ", ".join(".".join(map(str, item["loc"])) for item in exc.errors())
        else:
            fields = "environment configuration"
        raise SystemExit(f"Invalid settings: {fields}. Check proptrust/.env and any overriding environment variables.") from None
    if args.offline:
        try:
            from scripts.offline_demo import main as offline_main
        except ModuleNotFoundError:
            raise SystemExit("Offline dependencies missing. Run: python -m pip install -r requirements-dev.txt") from None
        print("Offline demo: Gemini mocked; database changes reset when stopped.", flush=True)
        asyncio.run(offline_main(port=args.port))
    else:
        if not asyncio.run(database_available(settings)):
            raise SystemExit(
                "MongoDB is unavailable. Start MongoDB or configure MONGODB_URI in proptrust/.env.\n"
                "To run the seeded demo without MongoDB: python run.py --offline"
            )
        uvicorn.run("app.main:create_app", factory=True, host="127.0.0.1", port=args.port, reload=True)


if __name__ == "__main__":
    main()
