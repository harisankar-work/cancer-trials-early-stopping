"""Download the trial records and cache the raw JSON.

    python -m src.download            use the cache if it is complete
    python -m src.download --refresh  download again

Every status is downloaded, not only finished trials, so that the report can
say how many were excluded per start year.
"""
import argparse
import datetime as dt
import gzip
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

from .config import (CONDITION, FIRST_YEAR, INTERVENTIONAL, LAST_YEAR,
                     PHASE_2_3, RAW, REPORTS)

BASE = "https://clinicaltrials.gov/api/v2"
FIELDS = "ProtocolSection|ConditionBrowseModule"
PAGE_SIZE = 1000
MIN_GAP = 1.0  # seconds between request starts, across all threads
_lock = threading.Lock()
_last = [0.0]


def _wait_turn():
    with _lock:
        pause = _last[0] + MIN_GAP - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        _last[0] = time.monotonic()


def get(path, params=None, tries=5):
    """GET with rate limiting, and retries for temporary failures only."""
    for attempt in range(tries):
        _wait_turn()
        problem = None
        try:
            r = requests.get(f"{BASE}/{path}", params=params, timeout=120)
            if r.status_code == 200:
                return r.json()
            if r.status_code != 429 and r.status_code < 500:
                raise ValueError(f"HTTP {r.status_code}: {r.text[:300]}")
            problem = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            problem = repr(e)
        if attempt < tries - 1:
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"gave up after {tries} tries: {problem}")


def fetch_all(params, fetch=get):
    """Follow page tokens to the end. Fail if the API's own count is not met."""
    pages, token, total = [], None, None
    while True:
        p = {**params, "pageSize": PAGE_SIZE, "countTotal": "true"}
        if token:
            p["pageToken"] = token
        page = fetch("studies", p)
        if total is None:
            total = page["totalCount"]
        pages.append(page["studies"])
        token = page.get("nextPageToken")
        if not token:
            break
    got = sum(len(s) for s in pages)
    if got != total:
        raise RuntimeError(f"API reported {total} trials but returned {got}")
    return pages, total


def year_params(year):
    return {"query.cond": CONDITION, "fields": FIELDS,
            "filter.advanced": f"{PHASE_2_3} AND "
            f"AREA[StartDate]RANGE[{year}-01-01,{year}-12-31]"}


def count(advanced, cond=None, status=None):
    p = {"filter.advanced": advanced, "pageSize": 1, "countTotal": "true",
         "fields": "NCTId"}
    if cond:
        p["query.cond"] = cond
    if status:
        p["filter.overallStatus"] = status
    return get("studies", p)["totalCount"]


def reference_counts():
    """Compare today's counts with those in the project brief."""
    india = f"{INTERVENTIONAL} AND AREA[LocationCountry]India"
    rows = [
        ("Cancer, Phase 2-3, worldwide", "COMPLETED", 20724, PHASE_2_3, CONDITION),
        ("Cancer, Phase 2-3, worldwide", "TERMINATED|WITHDRAWN", 7971, PHASE_2_3, CONDITION),
        ("India sites, all diseases", "COMPLETED", 3623, india, None),
        ("India sites, all diseases", "TERMINATED", 352, india, None),
        ("India sites, all diseases", "WITHDRAWN", 70, india, None),
        ("India sites, all diseases", "UNKNOWN", 681, india, None),
        ("India sites, cancer", "TERMINATED", 76, india, CONDITION),
    ]
    out = []
    for group, status, brief, advanced, cond in rows:
        now = count(advanced, cond, status)
        out.append({"group": group, "status": status, "brief": brief, "now": now,
                    "gap_pct": round(100 * (now - brief) / brief, 2)})
    return out


def download(refresh=False):
    manifest_path = RAW / "manifest.json"
    if manifest_path.exists() and not refresh:
        print("Using cached download from",
              json.loads(manifest_path.read_text())["downloaded_at_utc"])
        return
    manifest_path.unlink(missing_ok=True)
    for old in RAW.glob("*.json.gz"):
        old.unlink()

    before = get("version")
    refs = reference_counts()

    def one_year(year):
        pages, total = fetch_all(year_params(year))
        for i, studies in enumerate(pages, 1):
            with gzip.open(RAW / f"{year}_p{i:02d}.json.gz", "wt", encoding="utf-8") as f:
                json.dump(studies, f)
        print(year, total, flush=True)
        return total

    years = range(FIRST_YEAR, LAST_YEAR + 1)
    with ThreadPoolExecutor(3) as pool:
        per_year = dict(zip(years, pool.map(one_year, years)))

    whole = count(f"{PHASE_2_3} AND AREA[StartDate]RANGE"
                  f"[{FIRST_YEAR}-01-01,{LAST_YEAR}-12-31]", CONDITION)
    if sum(per_year.values()) != whole:
        raise RuntimeError(f"years sum to {sum(per_year.values())}, expected {whole}")
    no_start = count(f"{PHASE_2_3} AND AREA[StartDate]MISSING", CONDITION)
    after = get("version")
    if before != after:
        raise RuntimeError("registry was updated during the download; run again")

    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "reference_counts.json").write_text(json.dumps(refs, indent=2))
    # Written last: its presence means the download is complete.
    manifest_path.write_text(json.dumps({
        "downloaded_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "registry_version": after, "trials_per_start_year": per_year,
        "total": whole, "no_start_date_all_statuses": no_start}, indent=2))
    print("Downloaded", whole)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--refresh", action="store_true")
    RAW.mkdir(parents=True, exist_ok=True)
    download(a.parse_args().refresh)
