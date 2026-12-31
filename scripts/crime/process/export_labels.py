
"""Export a reproducible sample of successfully extracted articles for labelling."""

import argparse
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DB_PATH = ROOT / "data" / "news" / "working" / "articles.db"
OUTPUT_PATH = ROOT / "data" / "news" / "labels" / "labels.csv"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, default=50)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow replacing an existing output file.",
    )
    args = parser.parse_args()

    if args.sample <= 0:
        parser.error("--sample must be greater than zero")

    output = args.output
    if not output.is_absolute():
        output = ROOT / output

    if output.exists() and not args.overwrite:
        raise SystemExit(
            f"Output already exists: {output}\n"
            "Choose another --output path or explicitly pass --overwrite."
        )

    if not DB_PATH.exists():
        raise SystemExit(f"Database not found: {DB_PATH}")

    with sqlite3.connect(DB_PATH) as db:
        df = pd.read_sql_query(
            """
            SELECT url, title, text
            FROM articles
            WHERE status = 'ok'
            ORDER BY url
            """,
            db,
        )

    if df.empty:
        raise SystemExit("No successfully extracted articles found.")

    df = df.sample(
        n=min(args.sample, len(df)),
        random_state=1,
    ).reset_index(drop=True)

    for column in [
        "is_incident",
        "in_chennai",
        "crime_type",
        "locality",
        "incident_date",
    ]:
        df[column] = ""

    output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output, index=False, encoding="utf-8-sig")

    print(f"Exported {len(df)} rows to: {output}")


if __name__ == "__main__":
    main()
