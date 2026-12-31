"""Backfill news articles about a place from publisher sitemaps.

pip install requests trafilatura
python chennai_news_backscraper.py https://www.thehindu.com --start 2025-01-01 --end 2025-01-31
"""
import argparse, gzip, json, re, sqlite3, time
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from pathlib import Path
import requests
import trafilatura

UA = "StudentNewsResearchBot/0.1"
TERMS = re.compile(r"\bchennai\b|சென்னை", re.I)

session = requests.Session()
session.headers["User-Agent"] = UA


def get(url, delay):
    time.sleep(delay)
    try:
        r = session.get(url, timeout=30)
        r.raise_for_status()
    except requests.RequestException as e:
        print("skip", url, e)
        return None
    data = r.content
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def walk(sitemap, start, end, delay, seen):
    """Yield article URLs from a sitemap or sitemap index."""
    if sitemap in seen:
        return
    seen.add(sitemap)
    data = get(sitemap, delay)
    if not data:
        return
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        print("bad XML", sitemap)
        return
    is_index = root.tag.endswith("sitemapindex")
    for node in root:
        fields = {c.tag.split("}")[-1]: (c.text or "").strip() for c in node}
        loc, mod = fields.get("loc"), fields.get("lastmod", "")[:10]
        if not loc or (mod and mod < start):
            continue  # untouched since before the window
        if is_index:
            yield from walk(loc, start, end, delay, seen)
        else:
            yield loc  # lastmod may be later than publish date; checked after fetch


def main():
    p = argparse.ArgumentParser()
    p.add_argument("site")
    p.add_argument("--start", required=True, help="YYYY-MM-DD")
    p.add_argument("--end", required=True, help="YYYY-MM-DD")
    p.add_argument("--delay", type=float, default=2.0)
    ROOT = Path(__file__).resolve().parents[3]
    DEFAULT_DB = ROOT / "data" / "news" / "experiments" / "news.db"

    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    a = p.parse_args()

    base = "{0.scheme}://{0.netloc}".format(urlsplit(a.site))
    robots_txt = get(base + "/robots.txt", 0)
    if robots_txt is None:
        raise SystemExit("Could not read robots.txt; stopping.")
    robots = RobotFileParser()
    robots.parse(robots_txt.decode("utf-8", "replace").splitlines())
    sitemaps = robots.site_maps() or [base + "/sitemap.xml"]

    a.db.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(a.db)
    db.execute("""CREATE TABLE IF NOT EXISTS pages
        (url TEXT PRIMARY KEY, date TEXT, title TEXT, text TEXT, matched INT)""")

    seen = set()
    for sitemap in sitemaps:
        for url in walk(sitemap, a.start, a.end, a.delay, seen):
            if db.execute("SELECT 1 FROM pages WHERE url=?", (url,)).fetchone():
                continue  # resume support
            if not robots.can_fetch(UA, url):
                continue
            html = get(url, a.delay)
            if not html:
                continue
            out = trafilatura.extract(html, output_format="json",
                                      with_metadata=True, url=url)
            if not out:
                continue
            d = json.loads(out)
            date, title, text = d.get("date") or "", d.get("title") or "", d.get("text") or ""
            if not a.start <= date <= a.end:
                continue  # not stored, so a wider window can pick it up later
            matched = bool(TERMS.search(title)) or len(TERMS.findall(text)) >= 2
            db.execute("INSERT INTO pages VALUES (?,?,?,?,?)",
                       (url, date, title, text if matched else "", int(matched)))
            db.commit()
            if matched:
                print(date, title)


if __name__ == "__main__":
    main()
