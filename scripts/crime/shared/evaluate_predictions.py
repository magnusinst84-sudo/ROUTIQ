
import argparse
import csv
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

MANUAL_PATH = ROOT / "data/news/labels/labels_adjudicated_v5.csv"
PREDICTIONS_PATH = (
    ROOT / "data/news/models/gemini/"
    "predictions_gemini_3_5_flash_lite_v4.jsonl"
)

OUTPUT_CSV = ROOT / "data/news/models/gemini/evaluation_gemini_v4_v5_final_comparison.csv"
OUTPUT_SUMMARY = ROOT / "data/news/models/gemini/evaluation_gemini_v4_v5_final_summary.txt"

FIELD_PAIRS = [
    ("is_incident", "is_incident"),
    ("in_chennai", "in_chennai"),
    ("incident_type", "crime_type"),
    ("locality", "locality"),
    ("incident_date", "incident_date"),
]


def clean(value):
    """Convert empty values to None and normalize whitespace."""
    if value is None:
        return None

    value = str(value).strip()
    return value if value else None


def normalize(value, field):
    """Normalize values for comparison without changing source files."""
    value = clean(value)

    if value is None:
        return None

    value = " ".join(value.split()).casefold()

    if field == "incident_date":
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            try:
                return datetime.fromisoformat(value).date().isoformat()
            except ValueError:
                return value

    return value


def load_manual_labels():
    manual = {}

    with MANUAL_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)

        required = {"url", *(manual_field for _, manual_field in FIELD_PAIRS)}
        missing = required - set(reader.fieldnames or [])

        if missing:
            raise ValueError(
                f"Missing columns in manual labels: {sorted(missing)}"
            )

        for row in reader:
            url = clean(row.get("url"))

            if not url:
                raise ValueError("Manual labels contain an empty URL.")

            if url in manual:
                raise ValueError(f"Duplicate URL in manual labels: {url}")

            manual[url] = row

    return manual


def load_latest_predictions():
    latest = {}

    with PREDICTIONS_PATH.open(
        "r", encoding="utf-8"
    ) as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON on line {line_number}: {error}"
                )

            url = clean(record.get("url"))

            if not url:
                raise ValueError(
                    f"Missing URL in prediction record on line {line_number}"
                )

            # Later records replace earlier attempts for the same URL.
            latest[url] = record

    return latest


def get_prediction_fields(record):
    """
    Support either:
      {"url": ..., "status": "ok", "prediction": {...}}
    or:
      {"url": ..., "status": "ok", ...prediction fields...}
    """
    prediction = record.get("prediction")

    if isinstance(prediction, dict):
        return prediction

    return record


def evaluate():
    manual = load_manual_labels()
    predictions = load_latest_predictions()

    print("Manual URLs:", len(manual))
    print("Prediction URLs:", len(predictions))

    missing_predictions = set(manual) - set(predictions)
    extra_predictions = set(predictions) - set(manual)

    if missing_predictions:
        print("WARNING: Manual URLs missing predictions:",
              len(missing_predictions))

    if extra_predictions:
        print("WARNING: Predictions without manual labels:",
              len(extra_predictions))

    failed = {
        url: record
        for url, record in predictions.items()
        if record.get("status") != "ok"
    }

    if failed:
        print(f"Failed predictions: {len(failed)}")
        for url, record in failed.items():
            print(f"  - {url}")
            print(f"    Error: {record.get('error', 'No error message recorded')}")

    predictions = {
        url: record
        for url, record in predictions.items()
        if record.get("status") == "ok"
    }

    print(f"Successful predictions: {len(predictions)}")

    rows = []
    stats = {
        prediction_field: {
            "total": 0,
            "exact": 0,
            "manual_present": 0,
            "manual_present_exact": 0,
            "manual_present_prediction_missing": 0,
            "manual_blank_prediction_present": 0,
        }
        for prediction_field, _ in FIELD_PAIRS
    }

    for url, manual_row in manual.items():
        if url not in predictions:
            continue

        record = predictions[url]
        prediction = get_prediction_fields(record)

        output = {"url": url, "title": manual_row.get("title", "")}

        for prediction_field, manual_field in FIELD_PAIRS:
            manual_value = clean(manual_row.get(manual_field))
            gemini_value = clean(prediction.get(prediction_field))

            manual_normalized = normalize(manual_value, prediction_field)
            gemini_normalized = normalize(gemini_value, prediction_field)

            matches = manual_normalized == gemini_normalized

            output[f"manual_{prediction_field}"] = manual_value or ""
            output[f"gemini_{prediction_field}"] = gemini_value or ""
            output[f"{prediction_field}_exact_match"] = matches

            field_stats = stats[prediction_field]
            field_stats["total"] += 1

            if matches:
                field_stats["exact"] += 1

            if manual_normalized is not None:
                field_stats["manual_present"] += 1

                if matches:
                    field_stats["manual_present_exact"] += 1

                if gemini_normalized is None:
                    field_stats[
                        "manual_present_prediction_missing"
                    ] += 1

            elif gemini_normalized is not None:
                field_stats[
                    "manual_blank_prediction_present"
                ] += 1

        rows.append(output)

    if not rows:
        raise ValueError("No matching URLs found. Check the input files.")

    # Write detailed row-by-row comparison.
    columns = ["url", "title"]

    for prediction_field, _ in FIELD_PAIRS:
        columns.extend([
            f"manual_{prediction_field}",
            f"gemini_{prediction_field}",
            f"{prediction_field}_exact_match",
        ])

    with OUTPUT_CSV.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    # Write summary.
    summary = [
        "GEMINI PREDICTION EVALUATION — V4 - adjucated",
        "=" * 45,
        f"Manual annotation URLs: {len(manual)}",
        f"Latest prediction URLs: {len(predictions)}",
        f"Matched URLs evaluated: {len(rows)}",
        f"Missing predictions: {len(missing_predictions)}",
        f"Extra predictions: {len(extra_predictions)}",
        "",
        "FIELD METRICS",
        "=" * 45,
    ]

    for prediction_field, _ in FIELD_PAIRS:
        s = stats[prediction_field]

        all_accuracy = (
            100 * s["exact"] / s["total"]
            if s["total"] else 0
        )

        present_accuracy = (
            100 * s["manual_present_exact"] / s["manual_present"]
            if s["manual_present"] else 0
        )

        summary.extend([
            "",
            prediction_field,
            f"  Exact matches (all rows): "
            f"{s['exact']}/{s['total']} ({all_accuracy:.1f}%)",
            f"  Manual nonblank values: {s['manual_present']}",
            f"  Exact matches among manual nonblank values: "
            f"{s['manual_present_exact']}/"
            f"{s['manual_present']} ({present_accuracy:.1f}%)",
            f"  Manual value present, Gemini missing: "
            f"{s['manual_present_prediction_missing']}",
            f"  Manual blank, Gemini supplied a value: "
            f"{s['manual_blank_prediction_present']}",
        ])

    summary.extend([
        "",
        "Note: Exact matching is case-insensitive and ignores "
        "leading, trailing, and repeated whitespace.",
        "Crime type and locality equivalence may require manual review.",
        "These 50 articles are a preliminary benchmark, not a "
        "representative accuracy estimate.",
    ])

    OUTPUT_SUMMARY.write_text(
        "\n".join(summary) + "\n",
        encoding="utf-8",
    )

    print("\nEvaluation complete.")
    print("Comparison CSV:", OUTPUT_CSV)
    print("Summary:", OUTPUT_SUMMARY)
    print("\n" + "\n".join(summary))


if __name__ == "__main__":
    evaluate()
