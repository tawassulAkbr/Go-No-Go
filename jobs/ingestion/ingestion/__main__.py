import argparse
import os
import httpx
from pathlib import Path
from .pipeline import SNAPSHOT, ingest

parser = argparse.ArgumentParser()
parser.add_argument("--from-snapshot", nargs="?", type=Path, const=SNAPSHOT)
print(ingest(parser.parse_args().from_snapshot))
for service, endpoint in (("KB_URL", "/refresh"), ("ANALYST_URL", "/recompute")):
    if url := os.getenv(service):
        response = httpx.post(url.rstrip("/") + endpoint, timeout=120)
        response.raise_for_status()
        print(service, response.json())
