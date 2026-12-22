"""Pydantic schemas for API requests and extracted data."""

from __future__ import annotations

import re
import datetime as dt
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExtractRequest(BaseModel):
    """Incoming request payload for text extraction."""

    text: str = Field(..., min_length=1, max_length=5000, description="Unstructured text to extract from")

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Text must not be empty.")
        return cleaned


class ExtractionResult(BaseModel):
    """Structured data extracted from the text."""

    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, description="Person name, if present")
    date: Optional[dt.date] = Field(default=None, description="Transaction date in YYYY-MM-DD format")
    amount: Optional[float] = Field(default=None, description="Transaction amount as a number")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.strip().split())
        if not cleaned:
            return None
        # Basic sanity check: avoid accepting purely numeric names
        if cleaned.replace(" ", "").isdigit():
            raise ValueError("Name must not be purely numeric.")
        return cleaned

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        if value < 0:
            raise ValueError("Amount must not be negative.")
        return float(value)

    @field_validator("date", mode="before")
    @classmethod
    def parse_date(cls, value: object) -> object:
        """Accept ISO dates or common formats and normalize to date."""
        if value is None or value == "":
            return None
        if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
            return value
        if isinstance(value, dt.datetime):
            return value.date()
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return None
            # ISO format YYYY-MM-DD
            iso_match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw)
            if iso_match:
                return dt.date.fromisoformat(raw)
            # Common alternative formats
            for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d %B %Y", "%d %b %Y", "%B %d, %Y", "%b %d, %Y"):
                try:
                    return dt.datetime.strptime(raw, fmt).date()
                except ValueError:
                    continue
            # If nothing matches, let pydantic raise a clear error
            return raw
        return value


class ExtractResponse(BaseModel):
    """API response for a successful extraction."""

    name: Optional[str] = None
    date: Optional[str] = Field(default=None, description="Date formatted as YYYY-MM-DD")
    amount: Optional[float] = None

    @classmethod
    def from_result(cls, result: ExtractionResult) -> "ExtractResponse":
        return cls(
            name=result.name,
            date=result.date.isoformat() if result.date else None,
            amount=result.amount,
        )


class ErrorResponse(BaseModel):
    """Standard error response."""

    detail: str
