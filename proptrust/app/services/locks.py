import asyncio
from collections import defaultdict

# P0 runs one Uvicorn worker. DB version checks additionally reject stale writes.
request_locks = defaultdict(asyncio.Lock)
property_locks = defaultdict(asyncio.Lock)
