"""API routes for the AI Text Extractor."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from backend.config import settings
from backend.schemas import ErrorResponse, ExtractRequest, ExtractResponse
from backend.services.extractor import ExtractionError, ExtractorService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["extraction"])

# Single service instance; can be replaced in tests.
extractor_service = ExtractorService(settings=settings)


def get_extractor_service() -> ExtractorService:
    return extractor_service


@router.post(
    "/extract",
    response_model=ExtractResponse,
    responses={
        400: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
    },
)
def extract_text(payload: ExtractRequest) -> ExtractResponse:
    """Extract structured transaction info from unstructured text."""
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text must not be empty.")

    if len(text) > settings.max_text_length:
        raise HTTPException(
            status_code=400,
            detail=f"Text is too long. Maximum length is {settings.max_text_length} characters.",
        )

    service = get_extractor_service()
    try:
        result = service.extract(text)
    except ExtractionError as exc:
        message = str(exc)
        # Configuration errors are client/server config issues
        if "GROQ_API_KEY is not configured" in message:
            raise HTTPException(status_code=500, detail=message) from exc
        # Upstream/AI failures
        raise HTTPException(status_code=502, detail=message) from exc
    except Exception as exc:
        logger.exception("Unexpected error during extraction")
        raise HTTPException(status_code=500, detail="An unexpected error occurred during extraction.") from exc

    return ExtractResponse.from_result(result)
