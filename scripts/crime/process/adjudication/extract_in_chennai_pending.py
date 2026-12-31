"""Extract rows requiring manual adjudication of the `in_chennai` field.

Reads:  data/news/labels/evaluation_gemini_v4_adjucated_comparison.csv
Writes: data/news/labels/in_chennai_pending_adjudication.csv
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
INPUT_CSV = ROOT / "data/news/labels/evaluation_gemini_v4_adjucated_comparison.csv"
OUTPUT_CSV = ROOT / "data/news/labels/in_chennai_pending_adjudication.csv"


def norm(val):
    return (val or "").strip().casefold()


def is_settled_case(row):
    """Return True if the row matches one of the already-settled cases."""
    haystack = " ".join([
        row.get("title", ""),
        row.get("url", ""),
        row.get("manual_locality", ""),
        row.get("gemini_locality", ""),
        row.get("manual_incident_type", ""),
        row.get("gemini_incident_type", ""),
    ]).casefold()

    if "airport" in haystack:
        return True
    if "koyambedu" in haystack and ("drug" in haystack or "smuggl" in haystack):
        return True
    if "guduvanchery" in haystack and "murder" in haystack:
        return True
    if "tiruvallur" in haystack and ("drug" in haystack or "cartel" in haystack):
        return True
    if "cit nagar" in haystack and "cyber" in haystack:
        return True
    return False


def main():
    with INPUT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    pending = []
    for row in rows:
        m_inc = norm(row.get("manual_is_incident"))
        g_inc = norm(row.get("gemini_is_incident"))
        m_chn = norm(row.get("manual_in_chennai"))
        g_chn = norm(row.get("gemini_in_chennai"))

        # 3. Exclude rows where manual_is_incident is 'no'.
        if m_inc == "no":
            continue

        # 4. Exclude rows where gemini_is_incident is 'no', unless manual_is_incident is 'yes'.
        if g_inc == "no" and m_inc != "yes":
            continue

        # 1 & 2. Include rows where manual_in_chennai != gemini_in_chennai OR gemini_in_chennai == 'uncertain'.
        if m_chn == g_chn and g_chn != "uncertain":
            continue

        # 5. Exclude cases already settled.
        if is_settled_case(row):
            continue

        pending.append(row)

    with OUTPUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(pending)

    print(f"Extracted {len(pending)} rows to {OUTPUT_CSV}")
    for i, r in enumerate(pending, 1):
        print(f"{i}. {r.get('title', '')}\n   {r.get('url', '')}")


if __name__ == "__main__":
    main()
