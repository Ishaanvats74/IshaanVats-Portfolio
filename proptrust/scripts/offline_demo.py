"""Optional disposable local server. In-memory DB resets at exit; not for deployment."""
import asyncio
import argparse

import uvicorn
from mongomock_motor import AsyncMongoMockClient

from app.main import create_app
from scripts.seed import seed


async def main(port=8000):
    db = AsyncMongoMockClient(tz_aware=True).proptrust
    await seed(db)
    app = create_app(database=db)
    await uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="info")).serve()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    asyncio.run(main(parser.parse_args().port))
