import argparse
import os
import httpx
from pathlib import Path
from .pipeline import SNAPSHOT, ingest

parser = argparse.ArgumentParser()
parser.add_argument("--from-snapshot", nargs="?", type=Path, const=SNAPSHOT)
result = ingest(parser.parse_args().from_snapshot)
print(result)
for service, endpoint in (("KB_URL", "/refresh"), ("ANALYST_URL", "/recompute")):
    if url := os.getenv(service):
        response = httpx.post(url.rstrip("/") + endpoint, timeout=120)
        response.raise_for_status()
        print(service, response.json())
if url := os.getenv("AGENTOPS_URL"):
    response = httpx.post(
        url.rstrip("/") + "/drift/ingestion",
        json={"run_id": result["run_id"]},
        timeout=30,
    )
    response.raise_for_status()
    print("AgenticOps drift", response.json())
