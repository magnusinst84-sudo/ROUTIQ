"""Create the Stage 2 adjudicated dataset (labels_adjudicated_v2.csv).

Reads:  data/news/labels/labels_adjudicated_v1.csv
Writes: data/news/labels/labels_adjudicated_v2.csv
        data/news/labels/adjudication_decisions_v2.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
V1_PATH = ROOT / "data/news/labels/labels_adjudicated_v1.csv"
V2_PATH = ROOT / "data/news/labels/labels_adjudicated_v2.csv"
DECISIONS_PATH = ROOT / "data/news/labels/adjudication_decisions_v2.csv"

EXACT_URL_DECISIONS = {
    "https://menafn.com/1108738199/Five-Arrested-For-Drug-Smuggling-In-Chennai": (
        "yes",
        "Koyambedu drug-smuggling article confirmed in Chennai",
    ),
    "https://www.rediff.com/news/report/chennai-to-manipur-how-cops-cracked-odisha-womans-murder-case/20260830.htm": (
        "no",
        "Guduvanchery murder case outside Chennai study area",
    ),
    "https://www.thehindu.com/news/cities/chennai/tiruvallur-police-crack-down-on-multi-state-synthetic-drug-cartel-three-foreigners-held/article70253119.ece": (
        "no",
        "Tiruvallur synthetic drug cartel outside Chennai study area",
    ),
    "https://www.thehindu.com/news/cities/chennai/cybercriminals-siphon-off-2230-crore-from-tamil-nadu-rural-development-directorate-account/article71686118.ece": (
        "no",
        "CIT Nagar cybercrime article adjudicated as no for in_chennai",
    ),
}


def is_airport_incident(row):
    haystack = " ".join([
        row.get("title", ""),
        row.get("url", ""),
        row.get("locality", ""),
        row.get("text", ""),
    ]).casefold()
    return "chennai airport" in haystack or "airport" in row.get("title", "").casefold() or "airport" in row.get("locality", "").casefold()


def main():
    if not V1_PATH.exists():
        raise SystemExit(f"Missing required input file: {V1_PATH}")

    with V1_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        v1_rows = list(reader)

    v2_rows = []
    decisions = []

    for row in v1_rows:
        new_row = dict(row)
        url = (row.get("url") or "").strip()
        prev_val = (row.get("in_chennai") or "").strip()

        target_val = None
        reason = None

        if url in EXACT_URL_DECISIONS:
            target_val, reason = EXACT_URL_DECISIONS[url]
        elif is_airport_incident(row):
            target_val = "no"
            reason = "Chennai Airport-related incident adjudicated as no for in_chennai"

        if target_val is not None and prev_val != target_val:
            new_row["in_chennai"] = target_val
            decisions.append({
                "url": url,
                "previous_in_chennai": prev_val,
                "updated_in_chennai": target_val,
                "reason": reason,
            })

        v2_rows.append(new_row)

    # Validate: same row count, no duplicate URLs, no changes to other columns.
    assert len(v2_rows) == len(v1_rows), "Row count mismatch between V1 and V2"
    urls = [(r.get("url") or "").strip() for r in v2_rows]
    assert len(urls) == len(set(urls)), "Duplicate URLs found in V2"
    for r1, r2 in zip(v1_rows, v2_rows):
        for col in fieldnames:
            if col != "in_chennai":
                assert r1.get(col) == r2.get(col), f"Unexpected change in column {col}"

    with V2_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(v2_rows)

    with DECISIONS_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["url", "previous_in_chennai", "updated_in_chennai", "reason"],
        )
        writer.writeheader()
        writer.writerows(decisions)

    print(f"V1 rows: {len(v1_rows)} | V2 rows: {len(v2_rows)} | Total changes: {len(decisions)}")
    for i, d in enumerate(decisions, 1):
        print(f"{i}. {d['url']}")
        print(f"   {d['previous_in_chennai']} -> {d['updated_in_chennai']} ({d['reason']})")


if __name__ == "__main__":
    main()
