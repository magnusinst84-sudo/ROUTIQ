
import argparse
import json
import os
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
import unicodedata
import csv
import sys
from dotenv import load_dotenv
from google import genai
from google.genai import types

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts/crime/shared"))
from extraction_schema import ArticleExtraction, normalize_for_comparison

INPUT_PATH = ROOT / "data/news/labels/labels.csv"
OUTPUT_PATH = (
    ROOT / "data/news/models/gemini/predictions_gemini_3_5_flash_lite_v4.jsonl"
)

MODEL = "gemini-3.5-flash-lite"


class ArticleExtraction(BaseModel):

    is_incident: Literal["yes", "no"]
    is_incident_evidence: str | None

    in_chennai: Literal["yes", "no", "uncertain"]
    in_chennai_evidence: str | None

    incident_type: str | None
    incident_type_evidence: str | None

    locality: str | None
    locality_evidence: str | None

    location_reference: str | None
    location_reference_evidence: str | None

    location_role: Literal[
        "incident_location",
        "arrest_location",
        "investigation_location",
        "reporting_police_station",
        "other",
        "unknown"
    ]
    location_role_evidence: str | None

    incident_date: date | None
    incident_date_evidence: str | None


SYSTEM_INSTRUCTIONS = """
You are extracting structured information from news articles for a
research dataset about reported incidents in Chennai, India.

Use only the supplied article title and text. Do not use outside knowledge.

Definitions and rules:

1. is_incident:
   - "yes" when the article describes an actual event relevant
     to public safety or physical routing exposure.
   - Include road accidents, fatalities, hit-and-runs,
     construction accidents, structural collapses, fires,
     explosions, stampedes, robberies, thefts, assaults,
     murders and other relevant safety incidents.
   - "no" for political commentary, unsupported allegations,
     general prevention advice, announcements and historical
     retrospectives outside the target reporting period.
   - Exclude enforcement-only reports, such as customs seizures,
     when no relevant public-safety incident affecting routing
     is described.
   - An arrest alone does not establish an incident.
   - Do not infer an incident merely because an article discusses
     crime or mentions an investigation.

2. in_chennai:
   - "yes" only when the actual incident location is established
     as being in Chennai.
   - "no" when the actual incident is established as occurring
     outside Chennai.
   - "uncertain" when the incident location cannot be established.
   - A Chennai arrest, investigation, police station or news
     publication does not establish that the incident occurred
     in Chennai.
   - Do not automatically exclude Chennai Airport, but exclude
     enforcement-only reports that do not qualify as relevant
     public-safety incidents.
   - Never invent a geographic location.
   - Evidence must be an exact quotation from the article.

3. incident_type:
   - Give a short, specific, open-ended description of the incident
     type, using wording grounded in the article (e.g., Road accident,
     Hit-and-run, Chain snatching, Construction collapse, Stampede,
     Murder).
   - Do not force it into a predefined taxonomy or category mapping.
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

6. location_role:
   - Classify the role of the extracted locality / location_reference:
     "incident_location", "arrest_location", "investigation_location",
     "reporting_police_station", "other", or "unknown".
   - A police station mentioned in an article must not automatically
     become the incident location.

6. Evidence:
   - Evidence must be copied character-for-character from the supplied
     article title or text.
   - This rule applies to all languages and scripts, including Tamil,
     Malayalam, Hindi, Marathi and English.
   - Never correct spelling, grammar, spacing, punctuation, or formatting.
   - Never expand abbreviations or convert words between scripts.
     For example, do not change "CM" to "सीएम".
   - Do not join or split words, even if the resulting wording has
     the same meaning.
   - Preserve original Unicode characters, numerals and punctuation.
   - Evidence must be a continuous substring of the original article.
   - If you cannot reproduce an exact quotation, return null for
     that evidence field.
   - Never generate a paraphrase as evidence.
   - If a value is null, its evidence field must also be null.

7. incident_date:
   - Return a full date strictly in YYYY-MM-DD format.
   - The date must refer to the incident itself.
   - Do not use publication, update, arrest, court hearing,
     or investigation dates as incident dates.
   - If an article describes a date range, do not arbitrarily
     select one date.
   - If only a weekday, month, year, or vague time period is stated,
     return null.
   - If the incident date cannot be established, return null.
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

def normalize_for_comparison(text):
    """
    Normalise Unicode representation and whitespace for evidence matching.
    Does not modify the original evidence stored in the output.
    """
    text = unicodedata.normalize("NFC", text)
    return " ".join(text.split())


def validate_prediction(prediction, article):
    article_text = article["title"] + "\n" + article["text"]
    normalized_article = normalize_for_comparison(article_text)

    evidence_fields = [
        "is_incident_evidence",
        "in_chennai_evidence",
        "incident_type_evidence",
        "locality_evidence",
        "location_reference_evidence",
        "location_role_evidence",
        "incident_date_evidence",
    ]

    for field in evidence_fields:
        evidence = getattr(prediction, field)

        if evidence is not None:
            normalized_evidence = normalize_for_comparison(evidence)

            if normalized_evidence not in normalized_article:
                raise ValueError(
                    f"{field} is not an exact quotation from the article: "
                    f"{evidence!r}"
                )

    if prediction.incident_date is not None:
        if not isinstance(prediction.incident_date, date):
            raise ValueError("incident_date must be a date or null.")

    return prediction

def predict(client, article):
    max_attempts = 5

    for attempt in range(max_attempts):
        try:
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

            break

        except Exception as exc:
            error_message = str(exc)
            is_rate_limit = (
                "429" in error_message
                or "RESOURCE_EXHAUSTED" in error_message
            )
            is_temporary = (
                is_rate_limit
                or "503" in error_message
                or "UNAVAILABLE" in error_message
            )

            if not is_temporary or attempt == max_attempts - 1:
                raise

            if is_rate_limit:
                wait_seconds = 50
            else:
                wait_seconds = 10 * (2 ** attempt)

            print(
                f"Temporary Gemini error. "
                f"Retrying in {wait_seconds} seconds "
                f"(attempt {attempt + 1}/{max_attempts})..."
            )

            time.sleep(wait_seconds)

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
            time.sleep(5)

    print("\nRun finished.")
    print(f"Results saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
