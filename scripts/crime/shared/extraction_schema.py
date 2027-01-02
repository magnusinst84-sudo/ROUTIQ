"""Shared Pydantic schema and evidence normalization for crime article extraction."""
import unicodedata
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[3]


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
        "unknown",
    ]
    location_role_evidence: str | None

    incident_date: date | None
    incident_date_evidence: str | None


def normalize_for_comparison(text):
    """Normalise Unicode representation and whitespace for evidence matching."""
    text = unicodedata.normalize("NFC", text)
    return " ".join(text.split())
