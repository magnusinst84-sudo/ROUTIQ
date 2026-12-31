"""Archive audit helper: sample Chennai crime articles from news sites' sitemaps.

Run from the repo root:
  python scripts/crime/fetch/audit_sources.py thehindu.com newindianexpress.com dtnext.in

Obeys robots.txt, waits 3 s between requests and stops a site on 403 or 429.
It does NOT check terms of use: read those yourself.
Saves a timestamped CSV in data/news/.
"""
import csv
import gzip
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from datetime import datetime
import requests
from bs4 import BeautifulSoup

DATA = Path(__file__).resolve().parents[3] / "data" / "news"
AGENT = "ROUTIQ-student-research/0.1"  # add your college email here
CRIME = re.compile(r"(?<![a-z])(snatch|robb|mugg|waylai|waylay|stab|assault|"
                   r"molest|harass|murder|hack)", re.I)
PLACE = re.compile(r"\b((?:[A-Z][\w.'-]*\s){1,4}(?:Road|Street|Salai|Nagar|Junction|"
                   r"High Road|police station|police limits))\b")
SITEMAPS_PER_SITE, ARTICLES_PER_SITE = 30,25


class Blocked(Exception):
    pass


def get(url):
    time.sleep(3)
    r = requests.get(url, headers={"User-Agent": AGENT}, timeout=30)
    if r.status_code in (403, 429):
        raise Blocked(f"HTTP {r.status_code} on {url}")
    r.raise_for_status()
    return r.content


def spread(items, n):
    """Return up to n items evenly spaced through a list."""
    if n <= 0 or not items:
        return []

    if n == 1:
        return [items[0]]

    if len(items) <= n:
        return list(items)

    return [
        items[int(i * (len(items) - 1) / (n - 1))]
        for i in range(n)
    ]

def read_sitemap(url):
    data = get(url)
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    root = ET.fromstring(data)
    rows = []
    for node in root:
        f = {c.tag.split("}")[-1]: (c.text or "").strip() for c in node}
        if "loc" in f:
            rows.append((f["loc"], f.get("lastmod", "")))
    return root.tag.endswith("sitemapindex"), rows


def audit(site):
    host = f"https://www.{site}" if site.count(".") == 1 else f"https://{site}"
    robots = RobotFileParser()
    robots.parse(get(f"{host}/robots.txt").decode("utf-8", "replace").splitlines())
    queue = robots.site_maps() or [f"{host}/sitemap.xml"]

    found, read, listed = {}, 0, 0
    while queue and read < SITEMAPS_PER_SITE:
        url = queue.pop(0)
        if not robots.can_fetch(AGENT, url):
            continue
        try:
            is_index, rows = read_sitemap(url)
        except (requests.RequestException, ET.ParseError, OSError) as e:
            print(f"  skipped {url}: {type(e).__name__}")
            continue
        read += 1
        if is_index:  # sample evenly across the whole archive
            listed += len(rows)
            queue += spread(sorted(u for u, _ in rows), SITEMAPS_PER_SITE - read)
            continue
        for link, date in rows:
            path = urlsplit(link).path.lower()
            if "chennai" in path and CRIME.search(path):
                found[link] = date
    dates = sorted(d[:10] for d in found.values() if d)
    print(f"  {read} sitemaps read ({listed} listed), {len(found)} likely crime URLs, "
          f"lastmod {dates[0] if dates else '?'} to {dates[-1] if dates else '?'}")

    out = []
    for link in spread(sorted(found, key=lambda u: found[u]), ARTICLES_PER_SITE):
        if not robots.can_fetch(AGENT, link):
            print(f"  robots.txt disallows {link}")
            continue
        try:
            soup = BeautifulSoup(get(link), "html.parser")
        except requests.RequestException as e:
            print(f"  skipped {link}: {type(e).__name__}")
            continue
        text = " ".join(p.get_text(" ", strip=True) for p in soup.find_all("p"))
        title = soup.title.get_text(strip=True) if soup.title else ""
        places = sorted(set(PLACE.findall(f"{title}. {text}")))
        out.append({"site": site, "url": link, "lastmod": found[link], "title": text,
                    "words": len(text.split()), "place_guesses": "; ".join(places),
                    "is_chennai_crime (you)": "", "best_place (you)": "",
                    "street_level y/n (you)": ""})
    return out


def main(sites):
    if not sites:
        raise SystemExit(__doc__)

    DATA.mkdir(parents=True, exist_ok=True)
    rows = []

    for site in sites:
        print(site)
        try:
            rows += audit(site)
        except (Blocked, requests.RequestException) as e:
            print(f"  stopped: {e}")

    # Save once, after all sites have been processed.
    if rows:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = DATA / f"audit_{timestamp}.csv"

        counter = 1
        while output.exists():
            output = DATA / f"audit_{timestamp}_{counter}.csv"
            counter += 1

        with open(output, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

        print(f"{len(rows)} articles saved to {output}")
    else:
        print("No articles collected. Existing audit files were not modified.")
if __name__ == "__main__":
    main(sys.argv[1:])