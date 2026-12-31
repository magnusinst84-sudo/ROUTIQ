"""Fetch article text for the URLs in the GDELT export and store it in SQLite.

Install dependencies:
  pip install requests trafilatura

Run from the repository root:
  python scripts/crime/fetch/extract.py
  python scripts/crime/fetch/extract.py --all
  python scripts/crime/fetch/extract.py --retry
"""

import argparse
import csv
import json
import random
import sqlite3
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
import trafilatura

ROOT = Path(__file__).resolve().parents[3]

CSV_PATH = (
    ROOT / "data" / "news" / "raw"
    / "bq-results-20261231-123132-1798720351078.csv"
)

DB_PATH = ROOT / "data" / "news" / "working" / "articles.db"

UA = "StudentNewsResearchBot/0.1"
DELAY = 2.0  # seconds between requests to the same site

session = requests.Session()
session.headers["User-Agent"] = UA

last_hit, robots_cache = {}, {}


def polite_get(url):
    host = urlsplit(url).netloc
    wait = DELAY - (time.time() - last_hit.get(host, 0))

    if wait > 0:
        time.sleep(wait)

    try:
        return session.get(url, timeout=25)
    finally:
        last_hit[host] = time.time()


def allowed(url):
    parts = urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"

    if base not in robots_cache:
        r = polite_get(base + "/robots.txt")
        rp = RobotFileParser()

        if r.status_code in (401, 403, 429) or r.status_code >= 500:
            rp.parse(["User-agent: *", "Disallow: /"])
        else:
            rp.parse(r.text.splitlines() if r.ok else [])

        robots_cache[base] = rp

    return robots_cache[base].can_fetch(UA, url)


def fetch(url):
    """Return (status, http_code, title, published, text)."""
    try:
        if not allowed(url):
            return "blocked_by_robots", None, None, None, None

        r = polite_get(url)

        if r.status_code != 200:
            return "http_error", r.status_code, None, None, None

        out = trafilatura.extract(
            r.content,
            url=url,
            output_format="json",
            with_metadata=True,
        )

        d = json.loads(out) if out else {}
        text = d.get("text") or ""

        # Short extractions may indicate paywalls or error pages.
        status = "ok" if len(text) >= 300 else "thin"

        return status, 200, d.get("title"), d.get("date"), text

    except requests.RequestException:
        return "network_error", None, None, None, None

    except Exception as e:
        # One bad page must not stop the entire run.
        return f"parse_error: {type(e).__name__}", None, None, None, None


def main():
    p = argparse.ArgumentParser()

    p.add_argument("--sample", type=int, default=200)
    p.add_argument("--all", action="store_true")
    p.add_argument("--retry", action="store_true")

    a = p.parse_args()

    if a.sample <= 0 and not a.all:
        p.error("--sample must be greater than zero")

    if not CSV_PATH.exists():
        raise SystemExit(f"GDELT CSV not found: {CSV_PATH}")

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    if not a.all:
        rows = random.Random(42).sample(
            rows,
            min(a.sample, len(rows)),
        )

    db = sqlite3.connect(DB_PATH)

    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS articles (
                url TEXT PRIMARY KEY,
                first_seen TEXT,
                status TEXT,
                http_code INT,
                title TEXT,
                published TEXT,
                text TEXT
            )
        """)

        db.commit()

        tally = Counter()

        for i, row in enumerate(rows, 1):
            url = row["url"]

            old = db.execute(
                "SELECT status FROM articles WHERE url = ?",
                (url,),
            ).fetchone()

            # Never refetch successful articles or URLs blocked by robots.txt.
            # Other existing failures are retried only with --retry.
            if old and (
                old[0] == "ok"
                or old[0] == "blocked_by_robots"
                or not a.retry
            ):
                tally[old[0]] += 1
                continue

            result = fetch(url)

            db.execute(
                "INSERT OR REPLACE INTO articles VALUES (?, ?, ?, ?, ?, ?, ?)",
                (url, row["first_seen"], *result),
            )

            db.commit()

            tally[result[0]] += 1

            print(f"[{i}/{len(rows)}] {result[0]:18} {url}")

        print("\nSummary:", dict(tally))

    finally:
        db.close()


if __name__ == "__main__":
    main()
