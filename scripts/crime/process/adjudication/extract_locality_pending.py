"""Extract pending locality adjudication cases.

Reads:  data/news/labels/evaluation_gemini_v4_v2_comparison.csv
Writes: data/news/labels/locality_pending_adjudication.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
INPUT_CSV = ROOT / "data/news/labels/evaluation_gemini_v4_v2_comparison.csv"
OUTPUT_CSV = ROOT / "data/news/labels/locality_pending_adjudication.csv"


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
        m_loc = norm(row.get("manual_locality"))
        g_loc = norm(row.get("gemini_locality"))

        # Exclude rows where both locality values match (including both blank).
        if m_loc == g_loc:
            continue

        pending.append(row)

    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(pending)

    print(f"Total eligible rows (manual_is_incident=yes & manual_in_chennai=yes): {eligible}")
    print(f"Excluded rows due to being outside scope (manual_in_chennai!=yes): {excluded_outside_scope}")
    print(f"Pending locality disagreements: {len(pending)} -> {OUTPUT_CSV}")
    for i, r in enumerate(pending, 1):
        print(f"{i}. {r.get('title', '')}")
        print(f"   Manual: {r.get('manual_locality', '')}")
        print(f"   Gemini: {r.get('gemini_locality', '')}")


if __name__ == "__main__":
    main()
