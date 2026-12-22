"""Service layer for extracting structured data using the Groq LLM."""

from __future__ import annotations

import json
import logging
from typing import Any

from groq import Groq

from backend.config import Settings
from backend.schemas import ExtractionResult

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """Raised when extraction fails after retries or due to bad input."""


class ExtractorService:
    """Handles communication with Groq and validates the model output."""

    def __init__(self, settings: Settings, client: Groq | None = None) -> None:
        self.settings = settings
        self._client = client

    @property
    def client(self) -> Groq:
        if self._client is None:
            if not self.settings.groq_api_key:
                raise ExtractionError(
                    "GROQ_API_KEY is not configured. Set it in the .env file before running extraction."
                )
            self._client = Groq(
                api_key=self.settings.groq_api_key,
                timeout=self.settings.groq_timeout_seconds,
            )
        return self._client

    def _build_messages(self, text: str, retry_reason: str | None = None) -> list[dict[str, str]]:
        system_prompt = (
            "You are an information extraction assistant. "
            "Extract transaction details from the user's text and return ONLY valid JSON. "
            "The JSON must have exactly these keys: name, date, amount. "
            "Rules: "
            "(1) name: the person's name as a string, or null if not present. "
            "(2) date: the transaction date in YYYY-MM-DD format, or null if not present. "
            "Convert any date format you see to YYYY-MM-DD. "
            "(3) amount: the numeric amount as a number (no currency symbols, no commas), or null if not present. "
            "(4) Do not invent or guess missing values. Use null when information is missing or ambiguous. "
            "(5) Return JSON only. No markdown, no explanation, no extra keys."
        )

        user_prompt = f"Text:\n{text}"

        messages: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        if retry_reason:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Your previous response could not be validated. "
                        f"Reason: {retry_reason}. "
                        "Return ONLY a valid JSON object with keys name, date, amount."
                    ),
                }
            )

        return messages

    def _call_llm(self, messages: list[dict[str, str]]) -> str:
        try:
            client = self.client
        except ExtractionError:
            raise
        except Exception as exc:
            raise ExtractionError(f"AI service configuration error: {exc.__class__.__name__}.") from exc

        try:
            response = client.chat.completions.create(
                model=self.settings.groq_model,
                messages=messages,
                temperature=0,
                response_format={"type": "json_object"},
            )
        except ExtractionError:
            raise
        except Exception as exc:  # pragma: no cover - wrapped for clarity
            logger.exception("Groq API call failed")
            raise ExtractionError(f"AI service request failed: {exc.__class__.__name__}.") from exc

        try:
            content = response.choices[0].message.content
        except (AttributeError, IndexError, KeyError) as exc:
            raise ExtractionError("AI service returned an unexpected response format.") from exc

        if not content or not content.strip():
            raise ExtractionError("AI service returned an empty response.")

        return content.strip()

    def _parse_and_validate(self, raw_content: str) -> ExtractionResult:
        # Strip common markdown fences defensively
        content = raw_content.strip()
        if content.startswith("```"):
            # remove opening fence line and closing fence
            lines = content.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            content = "\n".join(lines).strip()

        try:
            data: Any = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Response was not valid JSON: {exc.msg}") from exc

        if not isinstance(data, dict):
            raise ValueError("Response JSON must be an object.")

        # Normalize common key variants defensively
        normalized = {
            "name": data.get("name"),
            "date": data.get("date"),
            "amount": data.get("amount"),
        }

        # Coerce amount strings like "1500" or "1,500.50"
        amount = normalized["amount"]
        if isinstance(amount, str):
            cleaned = amount.replace(",", "").strip()
            # remove common currency tokens/symbols
            for token in ["INR", "Rs.", "Rs", "₹", "$", "€", "£"]:
                cleaned = cleaned.replace(token, "")
            cleaned = cleaned.strip()
            if cleaned == "" or cleaned.lower() == "null":
                normalized["amount"] = None
            else:
                try:
                    normalized["amount"] = float(cleaned)
                except ValueError:
                    # leave as-is so pydantic reports a clear error
                    normalized["amount"] = amount

        # Treat empty strings as null for name/date
        for key in ("name", "date"):
            val = normalized[key]
            if isinstance(val, str) and not val.strip():
                normalized[key] = None

        return ExtractionResult.model_validate(normalized)

    def extract(self, text: str) -> ExtractionResult:
        """Extract structured data from text. Retries once on validation failure."""
        messages = self._build_messages(text)
        last_error: str | None = None

        for attempt in range(2):  # initial attempt + 1 retry
            raw = self._call_llm(messages)
            try:
                result = self._parse_and_validate(raw)
                logger.info("Extraction succeeded on attempt %d", attempt + 1)
                return result
            except Exception as exc:
                last_error = str(exc)
                logger.warning("Extraction validation failed on attempt %d: %s", attempt + 1, last_error)
                # Rebuild messages with retry reason for the next attempt
                messages = self._build_messages(text, retry_reason=last_error)

        raise ExtractionError(
            f"Could not extract valid structured data after retry. Last error: {last_error}"
        )
