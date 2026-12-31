"""Create the Stage 4 adjudicated dataset (labels_adjudicated_v4.csv).

Reads:  data/news/labels/labels_adjudicated_v3.csv
Writes: data/news/labels/labels_adjudicated_v4.csv
        data/news/labels/adjudication_decisions_v4.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
V3_PATH = ROOT / "data/news/labels/labels_adjudicated_v3.csv"
V4_PATH = ROOT / "data/news/labels/labels_adjudicated_v4.csv"
DECISIONS_PATH = ROOT / "data/news/labels/adjudication_decisions_v4.csv"

APPROVED_LOCALITIES = {
    "https://www.thehindu.com/news/cities/chennai/young-man-in-chennai-killed-after-crashing-his-bike-into-truck-parked-on-roadside/article67788147.ece": "Kandanchavadi",
    "https://www.vikatan.com/crime/three-police-man-suspended-in-bike-theft-case-in-chennai": "Virugambakkam",
    "https://navbharattimes.indiatimes.com/state/tamil-nadu/chennai/tamil-nadu-homeopath-doctor-kills-his-girl-friend-after-her-father-death-hide-dead-body-for-4-months-in-flat/articleshow/117764410.cms": "Thirumullaivoyal",
    "https://www.thehindu.com/news/cities/chennai/mechanic-two-juveniles-held-in-motorcycle-theft-case-in-kolathur/article70656767.ece": "Anjugam Nagar Third Cross Street",
    "https://www.manoramanews.com/crime/kuttapathram/2024/12/25/student-sexually-assaulted-in-chennai.html": "Anna University",
    "https://kumudam.com/Haryana-thieves-arrested-in-chennai-after-chain-snatching-near-otteri": "Otteri and Periamet",
    "https://www.vikatan.com/government-and-politics/bsp-leader-murder-case-8-surrender-in-chennai": "Perambur",
    "https://www.bignewsnetwork.com/news/274760789/tamil-nadu-health-minister-meets-medical-association-members-following-stabbing-incident-in-chennai": "Guindy",
    "https://menafn.com/1108738199/Five-Arrested-For-Drug-Smuggling-In-Chennai": "Koyambedu",
    "https://www.mangalorean.com/chennai-chain-snatching-accused-killed-in-police-firing-commissioner-claims-self-defence/": "Taramani",
}


def main():
    if not V3_PATH.exists():
        raise SystemExit(f"Missing required input file: {V3_PATH}")

    with V3_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        v3_rows = list(reader)

    v4_rows = []
    decisions = []

    for row in v3_rows:
        new_row = dict(row)
        url = (row.get("url") or "").strip()
        if url in APPROVED_LOCALITIES:
            prev_val = (row.get("locality") or "").strip()
            approved_val = APPROVED_LOCALITIES[url]
            new_row["locality"] = approved_val
            decisions.append({
                "url": url,
                "previous_locality": prev_val,
                "approved_locality": approved_val,
                "stage": "stage_4_locality",
            })
        v4_rows.append(new_row)

    # Validation
    assert len(v4_rows) == 50, f"Expected 50 rows, got {len(v4_rows)}"
    urls = [(r.get("url") or "").strip() for r in v4_rows]
    assert len(urls) == len(set(urls)), "Duplicate URLs found in V4"
    assert len(decisions) == 10, f"Expected 10 updates, got {len(decisions)}"
    for r3, r4 in zip(v3_rows, v4_rows):
        for col in fieldnames:
            if col != "locality":
                assert r3.get(col) == r4.get(col), f"Unexpected change in column {col}"

    with V4_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(v4_rows)

    with DECISIONS_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["url", "previous_locality", "approved_locality", "stage"],
        )
        writer.writeheader()
        writer.writerows(decisions)

    print("Validation passed:")
    print(f"  Rows in V4: {len(v4_rows)}")
    print(f"  Unique URLs: {len(set(urls))}")
    print(f"  Locality updates: {len(decisions)}")
    print(f"  Output dataset: {V4_PATH}")
    print(f"  Decision log:   {DECISIONS_PATH}")


if __name__ == "__main__":
    main()
