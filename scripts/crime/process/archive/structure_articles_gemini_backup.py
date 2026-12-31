
import argparse
import json
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

import csv
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel


ROOT = Path(__file__).resolve().parents[3]
INPUT_PATH = ROOT / "data/news/labels/labels.csv"
OUTPUT_PATH = (
    ROOT / "data/news/labels/predictions_gemini_3_5_flash_lite_v3.jsonl"
)

MODEL = "gemini-3.5-flash-lite"


class ArticleExtraction(BaseModel):

    is_incident: Literal["yes", "no"]
    is_incident_evidence: str

    in_chennai: Literal["yes", "no", "uncertain"]
    in_chennai_evidence: str

    crime_type: str | None
    crime_type_evidence: str | None

    locality: str | None
    locality_evidence: str | None

    location_reference: str | None
    location_reference_evidence: str | None

    incident_date: date | None
    incident_date_evidence: str | None


SYSTEM_INSTRUCTIONS = """
You are extracting structured information from news articles for a
research dataset about reported incidents in Chennai, India.

Use only the supplied article title and text. Do not use outside knowledge.

Definitions and rules:

1. is_incident:
   - "yes" only if the article describes an actual incident or event.
   - "no" for general news, opinion, prevention advice, announcements,
     court/legal developments without a sufficiently identifiable
     underlying incident, or unrelated reporting.

2. in_chennai:
   - "yes" when the article establishes that the incident occurred
     in Chennai.
   - "no" when the article establishes that the incident occurred
     outside Chennai.
   - Do not confuse a facility or landmark with a geographic exclusion.
   - Chennai Airport is not automatically outside the study area.
   - Do not claim a place is outside the configured BBOX without
     reliable geographic evidence.
   - If the incident location is ambiguous, use "uncertain".
   - Evidence must be an exact quotation from the article.

3. crime_type:
   - Give a short, specific description of the incident type, using
     wording grounded in the article.
   - Do not force it into a predefined taxonomy.
   - Use null if there is no actual incident or the type is unclear.

4. locality:
   - Extract the named locality or neighbourhood where the incident occurred.
   - Examples include Adyar, Guindy, Velachery and T. Nagar.
   - Do not classify airports, railway stations, malls, hospitals,
     individual buildings, or other facilities as localities.
   - Do not infer a locality from a nearby landmark.
   - Use null if no locality is explicitly established.

5. location_reference:
   - Extract a named landmark, facility, institution, or specific place
     associated with the incident, if explicitly stated.
   - Examples include Chennai Airport, a named railway station,
     or a named shopping mall.
   - Use null if no such place is stated.

6. Evidence:
   - Evidence must be copied verbatim from the article title or text.
   - Never write explanations, interpretations, or geographic assumptions
     in an evidence field.
   - If no exact supporting quotation exists, return null for the
     corresponding evidence field.
   - Each evidence field must contain a short exact quotation from
     the supplied title or text supporting the corresponding value.
   - Do not invent quotations.
   - If a value is null, its evidence field must also be null.

7. incident_date:
   - Return a full date strictly in YYYY-MM-DD format.
   - If only a weekday, month, year, or vague time period is stated,
     return null.
   - Never calculate a date from an article publication date.

Return only the structured fields defined by the output schema.
"""


def load_articles():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_PATH}")

    with INPUT_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        required = {"url", "title", "text"}
        missing = required - set(reader.fieldnames or [])

        if missing:
            raise ValueError(f"Missing input columns: {sorted(missing)}")

        articles = []
        for row in reader:
            articles.append({
                "url": (row.get("url") or "").strip(),
                "title": (row.get("title") or "").strip(),
                "text": (row.get("text") or "").strip(),
            })

    if not articles:
        raise ValueError("Input CSV contains no articles.")

    if any(not row["url"] for row in articles):
        raise ValueError("At least one input row has an empty URL.")

    urls = [row["url"] for row in articles]
    if len(urls) != len(set(urls)):
        raise ValueError("Duplicate URLs found in input CSV.")

    return articles


def load_completed_urls():
    if not OUTPUT_PATH.exists():
        return set()

    completed = set()

    with OUTPUT_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue

            record = json.loads(line)
            if record.get("status") == "ok":
                completed.add(record["url"])

    return completed


def build_prompt(article):
    return f"""
ARTICLE TITLE:
{article['title']}

ARTICLE TEXT:
{article['text']}
"""

def validate_prediction(prediction, article):
    article_text = article["title"] + "\n" + article["text"]

    evidence_fields = [
        "is_incident_evidence",
        "in_chennai_evidence",
        "crime_type_evidence",
        "locality_evidence",
        "location_reference_evidence",
        "incident_date_evidence",
    ]

    for field in evidence_fields:
        evidence = getattr(prediction, field)

        if evidence is not None and evidence not in article_text:
            raise ValueError(
                f"{field} is not an exact quotation from the article: "
                f"{evidence!r}"
            )

    if prediction.incident_date is not None:
        if not isinstance(prediction.incident_date, date):
            raise ValueError("incident_date must be a date or null.")

    return prediction

def predict(client, article):
    response = client.models.generate_content(
        model=MODEL,
        contents=build_prompt(article),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTIONS,
            response_mime_type="application/json",
            response_schema=ArticleExtraction,
            thinking_config=types.ThinkingConfig(
                thinking_level="minimal"
            ),
        ),
    )

    if response.parsed is not None:
        parsed = response.parsed
        if isinstance(parsed, ArticleExtraction):
            prediction = parsed
        else:
            prediction = ArticleExtraction.model_validate(parsed)

    else:
        if not response.text:
            raise ValueError("Gemini returned an empty response.")

        prediction = ArticleExtraction.model_validate_json(response.text)

    return validate_prediction(prediction, article)

def append_record(record):
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def main():
    parser = argparse.ArgumentParser(
        description="Blind article extraction using Gemini."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of new articles to process.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Continue an existing prediction file.",
    )
    args = parser.parse_args()

    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1.")

    if OUTPUT_PATH.exists() and not args.resume:
        raise SystemExit(
            f"Output already exists: {OUTPUT_PATH}\n"
            "Use --resume to continue it. Do not delete it casually."
        )

    load_dotenv(ROOT / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit(
            "GEMINI_API_KEY was not found. Check your root .env file."
        )

    articles = load_articles()
    completed = load_completed_urls() if args.resume else set()

    pending = [a for a in articles if a["url"] not in completed]

    if args.limit is not None:
        pending = pending[:args.limit]

    if not pending:
        print("No pending articles. All input URLs already have predictions.")
        return

    print(f"Model: {MODEL}")
    print(f"Input articles: {len(articles)}")
    print(f"Already completed: {len(completed)}")
    print(f"To process this run: {len(pending)}")
    print(f"Output: {OUTPUT_PATH}")

    client = genai.Client(api_key=api_key)

    for index, article in enumerate(pending, start=1):
        print(f"\n[{index}/{len(pending)}] Processing article...")

        record = {
            "url": article["url"],
            "model": MODEL,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }

        try:
            prediction = predict(client, article)
            record["status"] = "ok"
            record["prediction"] = prediction.model_dump(mode="json")

            append_record(record)
            print("Saved prediction.")

        except Exception as exc:
            record["status"] = "error"
            record["error"] = f"{type(exc).__name__}: {exc}"

            append_record(record)
            print(f"Saved error record: {type(exc).__name__}: {exc}")

        if index < len(pending):
            time.sleep(2)

    print("\nRun finished.")
    print(f"Results saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
