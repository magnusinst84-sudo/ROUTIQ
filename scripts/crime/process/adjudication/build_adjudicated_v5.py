"""Create the Stage 5 adjudicated dataset (labels_adjudicated_v5.csv).

Reads:  data/news/labels/labels_adjudicated_v4.csv
Writes: data/news/labels/labels_adjudicated_v5.csv
        data/news/labels/adjudication_decisions_v5.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
V4_PATH = ROOT / "data/news/labels/labels_adjudicated_v4.csv"
V5_PATH = ROOT / "data/news/labels/labels_adjudicated_v5.csv"
DECISIONS_PATH = ROOT / "data/news/labels/adjudication_decisions_v5.csv"

APPROVED_DATES = {
    "https://www.thehindu.com/news/cities/chennai/young-man-in-chennai-killed-after-crashing-his-bike-into-truck-parked-on-roadside/article67788147.ece": "2024-01-28",
    "https://www.hindustantimes.com/india-news/gangster-shot-dead-in-chennai-10kg-drugs-sickle-seized-from-car-101726688098306.html": "2024-09-18",
    "https://www.lokmat.com/national/stampede-on-beach-in-chennai-during-air-force-airshow-5-killed-250-injured-a-a992/": "2024-10-06",
    "https://www.bignewsnetwork.com/news/274760789/tamil-nadu-health-minister-meets-medical-association-members-following-stabbing-incident-in-chennai": "2024-11-13",
    "https://www.mangalorean.com/chennai-chain-snatching-accused-killed-in-police-firing-commissioner-claims-self-defence/": "2024-10-09",
}


def main():
    if not V4_PATH.exists():
        raise SystemExit(f"Missing required input file: {V4_PATH}")

    with V4_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        v4_rows = list(reader)

    v5_rows = []
    decisions = []

    for row in v4_rows:
        new_row = dict(row)
        url = (row.get("url") or "").strip()
        if url in APPROVED_DATES:
            prev_val = (row.get("incident_date") or "").strip()
            approved_val = APPROVED_DATES[url]
            new_row["incident_date"] = approved_val
            decisions.append({
                "url": url,
                "previous_incident_date": prev_val,
                "approved_incident_date": approved_val,
                "stage": "stage_5_incident_date",
            })
        v5_rows.append(new_row)

    # Validation
    assert len(v5_rows) == 50, f"Expected 50 rows, got {len(v5_rows)}"
    urls = [(r.get("url") or "").strip() for r in v5_rows]
    assert len(urls) == len(set(urls)), "Duplicate URLs found in V5"
    assert len(decisions) == 5, f"Expected 5 updates, got {len(decisions)}"
    for r4, r5 in zip(v4_rows, v5_rows):
        for col in fieldnames:
            if col != "incident_date":
                assert r4.get(col) == r5.get(col), f"Unexpected change in column {col}"

    with V5_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(v5_rows)

    with DECISIONS_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["url", "previous_incident_date", "approved_incident_date", "stage"],
        )
        writer.writeheader()
        writer.writerows(decisions)

    print("Validation passed:")
    print(f"  Rows in V5: {len(v5_rows)}")
    print(f"  Unique URLs: {len(set(urls))}")
    print(f"  Incident-date updates: {len(decisions)}")
    print(f"  Output dataset: {V5_PATH}")
    print(f"  Decision log:   {DECISIONS_PATH}")


if __name__ == "__main__":
    main()
