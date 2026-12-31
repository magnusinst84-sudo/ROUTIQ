"""Create the Stage 3 adjudicated dataset (labels_adjudicated_v3.csv).

Reads:  data/news/labels/labels_adjudicated_v2.csv
Writes: data/news/labels/labels_adjudicated_v3.csv
        data/news/labels/adjudication_decisions_v3.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
V2_PATH = ROOT / "data/news/labels/labels_adjudicated_v2.csv"
V3_PATH = ROOT / "data/news/labels/labels_adjudicated_v3.csv"
DECISIONS_PATH = ROOT / "data/news/labels/adjudication_decisions_v3.csv"

APPROVED_TYPES = {
    "https://www.thehindu.com/news/cities/chennai/young-man-in-chennai-killed-after-crashing-his-bike-into-truck-parked-on-roadside/article67788147.ece": "road accident",
    "https://www.thehindu.com/news/cities/chennai/chennai-police-arrest-three-from-west-bengal-in-sbi-reward-points-scam/article68682178.ece": "cybercrime",
    "https://www.vikatan.com/crime/three-police-man-suspended-in-bike-theft-case-in-chennai": "theft",
    "https://newstodaynet.com/2025/05/05/gang-arrested-near-sivakasi-for-diamond-heist-in-vadapalani/": "robbery",
    "https://navbharattimes.indiatimes.com/state/tamil-nadu/chennai/tamil-nadu-homeopath-doctor-kills-his-girl-friend-after-her-father-death-hide-dead-body-for-4-months-in-flat/articleshow/117764410.cms": "murder",
    "https://www.lokmat.com/national/stampede-on-beach-in-chennai-during-air-force-airshow-5-killed-250-injured-a-a992/": "stampede",
    "https://www.thehindu.com/news/cities/chennai/mechanic-two-juveniles-held-in-motorcycle-theft-case-in-kolathur/article70656767.ece": "theft",
    "https://www.manoramanews.com/crime/kuttapathram/2024/12/25/student-sexually-assaulted-in-chennai.html": "sexual assault",
    "https://kumudam.com/Haryana-thieves-arrested-in-chennai-after-chain-snatching-near-otteri": "chain snatching",
    "https://www.vikatan.com/government-and-politics/bsp-leader-murder-case-8-surrender-in-chennai": "murder",
    "https://www.bignewsnetwork.com/news/274760789/tamil-nadu-health-minister-meets-medical-association-members-following-stabbing-incident-in-chennai": "attempted murder",
    "https://menafn.com/1108738199/Five-Arrested-For-Drug-Smuggling-In-Chennai": "drug smuggling",
    "https://www.mangalorean.com/chennai-chain-snatching-accused-killed-in-police-firing-commissioner-claims-self-defence/": "chain snatching",
    "https://www.thehindu.com/news/cities/chennai/neighbour-rescues-elderly-woman-from-robber-in-chennai-domestic-help-arrested/article69625212.ece": "attempted robbery with assault",
}


def main():
    if not V2_PATH.exists():
        raise SystemExit(f"Missing required input file: {V2_PATH}")

    with V2_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        v2_rows = list(reader)

    type_col = "incident_type" if "incident_type" in fieldnames else "crime_type"

    v3_rows = []
    decisions = []

    for row in v2_rows:
        new_row = dict(row)
        url = (row.get("url") or "").strip()
        if url in APPROVED_TYPES:
            prev_val = (row.get(type_col) or "").strip()
            approved_val = APPROVED_TYPES[url]
            new_row[type_col] = approved_val
            decisions.append({
                "url": url,
                "previous_incident_type": prev_val,
                "approved_incident_type": approved_val,
                "stage": "stage_3_incident_type",
            })
        v3_rows.append(new_row)

    # Validation
    assert len(v3_rows) == 50, f"Expected 50 rows, got {len(v3_rows)}"
    urls = [(r.get("url") or "").strip() for r in v3_rows]
    assert len(urls) == len(set(urls)), "Duplicate URLs found in V3"
    assert len(decisions) == 14, f"Expected 14 updates, got {len(decisions)}"
    for r2, r3 in zip(v2_rows, v3_rows):
        for col in fieldnames:
            if col != type_col:
                assert r2.get(col) == r3.get(col), f"Unexpected change in column {col}"

    with V3_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(v3_rows)

    with DECISIONS_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["url", "previous_incident_type", "approved_incident_type", "stage"],
        )
        writer.writeheader()
        writer.writerows(decisions)

    print("Validation passed:")
    print(f"  Rows in V3: {len(v3_rows)}")
    print(f"  Unique URLs: {len(set(urls))}")
    print(f"  Incident-type updates: {len(decisions)} (column: {type_col})")
    print(f"  Output dataset: {V3_PATH}")
    print(f"  Decision log:   {DECISIONS_PATH}")


if __name__ == "__main__":
    main()
