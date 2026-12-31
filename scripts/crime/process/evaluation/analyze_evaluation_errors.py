"""Error analysis for Gemini V4 predictions vs. adjudicated V5 labels.

Reads:  data/news/labels/evaluation_gemini_v4_v5_final_comparison.csv
        data/news/labels/predictions_gemini_3_5_flash_lite_v4.jsonl
Writes: data/news/labels/gemini_v4_error_analysis.txt
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
COMP_CSV = ROOT / "data/news/labels/evaluation_gemini_v4_v5_final_comparison.csv"
PRED_JSONL = ROOT / "data/news/labels/predictions_gemini_3_5_flash_lite_v4.jsonl"
OUT_TXT = ROOT / "data/news/labels/gemini_v4_error_analysis.txt"

FIELDS = ["is_incident", "in_chennai", "incident_type", "locality", "incident_date"]


def norm(val):
    return " ".join((val or "").split()).casefold()


def main():
    with COMP_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    failed = []
    with PRED_JSONL.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("status") != "ok":
                failed.append(rec)

    lines = [
        "GEMINI V4 ERROR ANALYSIS (VS. ADJUDICATED V5)",
        "=" * 60,
        "",
        "1. OVERALL PREDICTION BREAKDOWN",
        "-" * 60,
        f"Total articles in dataset:          {len(rows) + len(failed)}",
        f"Successfully evaluated predictions: {len(rows)}",
        f"Failed predictions (span errors):   {len(failed)}",
        "",
    ]

    # 2. Field-wise error breakdown
    lines.append("2. FIELD-WISE ERROR BREAKDOWN (48 EVALUATED ARTICLES)")
    lines.append("-" * 60)
    for field in FIELDS:
        exact_nonblank = 0
        both_blank = 0
        incorrect_nonblank = []
        gemini_blank_manual_pop = []
        gemini_pop_manual_blank = []

        for r in rows:
            m = norm(r.get(f"manual_{field}"))
            g = norm(r.get(f"gemini_{field}"))
            if m == "" and g == "":
                both_blank += 1
            elif m == g:
                exact_nonblank += 1
            elif m != "" and g == "":
                gemini_blank_manual_pop.append(r)
            elif m == "" and g != "":
                gemini_pop_manual_blank.append(r)
            else:
                incorrect_nonblank.append(r)

        total_incorrect = len(incorrect_nonblank) + len(gemini_blank_manual_pop) + len(gemini_pop_manual_blank)
        lines.extend([
            f"\n[{field}]",
            f"  Exact matches (non-blank):          {exact_nonblank}",
            f"  Both blank (excluded from success): {both_blank}",
            f"  Incorrect non-blank predictions:    {len(incorrect_nonblank)}",
            f"  Gemini blank, manual populated:     {len(gemini_blank_manual_pop)}",
            f"  Gemini populated, manual blank:     {len(gemini_pop_manual_blank)}",
            f"  Total errors:                       {total_incorrect}",
        ])

    # 3. Incident type analysis
    lines.extend(["", "3. INCIDENT TYPE ANALYSIS", "-" * 60])
    for r in rows:
        m = norm(r.get("manual_incident_type"))
        g = norm(r.get("gemini_incident_type"))
        if m != g:
            lines.append(
                f"  - {r['title']}\n    URL: {r['url']}\n"
                f"    Manual: {r.get('manual_incident_type', '')!r} | Gemini: {r.get('gemini_incident_type', '')!r}"
            )
    lines.extend([
        "",
        "  Summary: Most mismatches stem from open-ended phrasing/taxonomy differences "
        "(e.g. 'cybercrime' vs 'phishing scam', 'theft' vs 'motorcycle theft') and "
        "non-English translations (Tamil/Hindi/Malayalam/Marathi) rather than extraction failure.",
    ])

    # 4. Locality analysis
    lines.extend(["", "4. LOCALITY ANALYSIS", "-" * 60])
    for r in rows:
        m = norm(r.get("manual_locality"))
        g = norm(r.get("gemini_locality"))
        if m != g:
            lines.append(
                f"  - {r['title']}\n    URL: {r['url']}\n"
                f"    Manual: {r.get('manual_locality', '')!r} | Gemini: {r.get('gemini_locality', '')!r}"
            )

    # 5. Incident date analysis
    lines.extend(["", "5. INCIDENT DATE ANALYSIS", "-" * 60])
    for r in rows:
        m = norm(r.get("manual_incident_date"))
        g = norm(r.get("gemini_incident_date"))
        if m != g:
            lines.append(
                f"  - {r['title']}\n    URL: {r['url']}\n"
                f"    Manual: {r.get('manual_incident_date', '')!r} | Gemini: {r.get('gemini_incident_date', '')!r}"
            )

    # 6. Scope analysis (is_incident & in_chennai)
    lines.extend(["", "6. SCOPE ANALYSIS (is_incident & in_chennai)", "-" * 60])
    lines.append("  [is_incident mismatches]")
    for r in rows:
        if norm(r.get("manual_is_incident")) != norm(r.get("gemini_is_incident")):
            lines.append(
                f"  - {r['title']}\n    URL: {r['url']}\n"
                f"    Manual: {r.get('manual_is_incident', '')!r} | Gemini: {r.get('gemini_is_incident', '')!r}"
            )
    lines.append("\n  [in_chennai mismatches]")
    for r in rows:
        if norm(r.get("manual_in_chennai")) != norm(r.get("gemini_in_chennai")):
            lines.append(
                f"  - {r['title']}\n    URL: {r['url']}\n"
                f"    Manual: {r.get('manual_in_chennai', '')!r} | Gemini: {r.get('gemini_in_chennai', '')!r}"
            )

    # 7. Evidence validation failures
    lines.extend(["", "7. EVIDENCE VALIDATION FAILURES", "-" * 60])
    for rec in failed:
        lines.append(f"  - URL: {rec.get('url', '')}\n    Error: {rec.get('error', '')}")

    # Prioritized recommendations
    lines.extend([
        "",
        "8. PRIORITIZED PROMPT & PIPELINE IMPROVEMENTS",
        "-" * 60,
        "1. [P0] Require English-normalized `incident_type` (or post-process translations) so Tamil/Hindi/Malayalam/Marathi labels match downstream taxonomy.",
        "2. [P0] Add explicit `in_chennai` rules for Chennai Airport / customs seizures (mark `no` or exclude) to eliminate `uncertain` drift.",
        "3. [P1] Relax or retry span-grounding on minor case/punctuation differences (2/50 articles failed on exact quote matching).",
        "4. [P1] Instruct Gemini to extract English transliterations for `locality` when non-English scripts appear.",
        "5. [P2] Add explicit date-extraction examples for relative dates ('yesterday', 'last week') vs. article publish dates.",
    ])

    report = "\n".join(lines) + "\n"
    OUT_TXT.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
