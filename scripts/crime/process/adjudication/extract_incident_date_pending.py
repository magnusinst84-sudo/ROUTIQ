"""Extract pending incident_date adjudication cases.

Reads:  data/news/labels/evaluation_gemini_v4_v2_comparison.csv
Writes: data/news/labels/incident_date_pending_adjudication.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
INPUT_CSV = ROOT / "data/news/labels/evaluation_gemini_v4_v2_comparison.csv"
OUTPUT_CSV = ROOT / "data/news/labels/incident_date_pending_adjudication.csv"


def norm(val):
    return " ".join((val or "").split()).casefold()


def main():
    with INPUT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    eligible = 0
    excluded_outside_scope = 0
    pending = []

    for row in rows:
        if norm(row.get("manual_is_incident")) != "yes":
            continue

        if norm(row.get("manual_in_chennai")) != "yes":
            excluded_outside_scope += 1
            continue

        eligible += 1
        m_date = norm(row.get("manual_incident_date"))
        g_date = norm(row.get("gemini_incident_date"))

        # Exclude rows where both dates match (including both blank).
        if m_date == g_date:
            continue

        pending.append(row)

    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(pending)

    print(f"Total eligible rows (manual_is_incident=yes & manual_in_chennai=yes): {eligible}")
    print(f"Excluded rows due to being outside scope (manual_in_chennai!=yes): {excluded_outside_scope}")
    print(f"Pending incident_date disagreements: {len(pending)} -> {OUTPUT_CSV}")
    for i, r in enumerate(pending, 1):
        print(f"{i}. {r.get('title', '')}")
        print(f"   Manual: {r.get('manual_incident_date', '')}")
        print(f"   Gemini: {r.get('gemini_incident_date', '')}")


if __name__ == "__main__":
    main()
