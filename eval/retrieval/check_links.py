"""Check every distinct URL in the human relevance review sheet.

Usage: python eval/retrieval/check_links.py
The dated CSV is diagnostic only: a 403/429 can mean bot blocking rather than a dead page.
"""

import csv
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "review_sheet.csv"
OUTPUT = HERE / f"link_check_{date.today().isoformat()}.csv"
HEADERS = ["candidate_card_id", "candidate_url", "status", "http_code", "final_url", "detail"]


def check(url: str) -> tuple[str, str, str, str]:
    parts = urlsplit(url)
    if parts.netloc == "crates.io" and parts.path.startswith("/crates/"):
        # The crates.io web app returns 404 to some automated clients even
        # when its public registry API confirms the crate exists.
        crate = parts.path.removeprefix("/crates/").strip("/")
        api_url = f"https://crates.io/api/v1/crates/{crate}"
        try:
            request = Request(api_url, headers={"User-Agent": "GoNoGoLinkReview/1.0 (academic)"})
            with urlopen(request, timeout=15) as response:
                response.read(512)
                return "registry_confirmed", str(response.status), url, "Registry API confirms crate; web page needs JavaScript."
        except (HTTPError, URLError, TimeoutError, OSError):
            pass
    last = None
    for attempt in range(2):
        request = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; GoNoGoLinkReview/1.0)"})
        try:
            with urlopen(request, timeout=15) as response:
                response.read(512)
                return "opens", str(response.status), response.geturl(), ""
        except HTTPError as error:
            last = ("blocked_or_limited" if error.code in (401, 403, 429) else "http_error", str(error.code), error.geturl(), str(error.reason))
            if error.code not in (429, 500, 502, 503, 504):
                return last
        except (URLError, TimeoutError, OSError) as error:
            last = ("network_error", "", url, str(error))
        if attempt == 0:
            time.sleep(1)
    assert last is not None
    return last


def main() -> None:
    with SOURCE.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    urls = sorted({row["candidate_url"].strip() for row in rows if row["candidate_url"].strip()})
    results = {}
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(check, url): url for url in urls}
        for future in as_completed(futures):
            url = futures[future]
            results[url] = future.result()
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite a previous check: {OUTPUT}")
    with OUTPUT.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=HEADERS)
        writer.writeheader()
        for row in rows:
            url = row["candidate_url"].strip()
            status, code, final_url, detail = results.get(url, ("missing_url", "", "", ""))
            writer.writerow({"candidate_card_id": row["candidate_card_id"], "candidate_url": url, "status": status, "http_code": code, "final_url": final_url, "detail": detail})
    summary = {}
    for status, *_ in results.values():
        summary[status] = summary.get(status, 0) + 1
    print(f"Checked {len(urls)} distinct links across {len(rows)} rows. {summary}")
    print(OUTPUT)


if __name__ == "__main__":
    main()
