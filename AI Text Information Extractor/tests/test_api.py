"""Automated tests for the AI Text Extractor API."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.api.routes import get_extractor_service
from backend.config import Settings
from backend.services.extractor import ExtractionError, ExtractorService


class FakeChoice:
    def __init__(self, content: str) -> None:
        self.message = type("Msg", (), {"content": content})()


class FakeResponse:
    def __init__(self, content: str) -> None:
        self.choices = [FakeChoice(content)]


class FakeCompletions:
    def __init__(self, contents: list[str | Exception]) -> None:
        self._contents = list(contents)
        self.calls: list[dict[str, Any]] = []

    def create(self, **kwargs: Any) -> FakeResponse:
        self.calls.append(kwargs)
        if not self._contents:
            raise RuntimeError("No more fake responses configured")
        next_item = self._contents.pop(0)
        if isinstance(next_item, Exception):
            raise next_item
        return FakeResponse(next_item)


class FakeGroqClient:
    def __init__(self, contents: list[str | Exception]) -> None:
        self.chat = type("Chat", (), {})()
        self.chat.completions = FakeCompletions(contents)


@pytest.fixture()
def app():
    return create_app()


@pytest.fixture()
def client(app):
    return TestClient(app)


def make_service(contents: list[str | Exception]) -> ExtractorService:
    settings = Settings(groq_api_key="test-key", groq_model="llama-3.1-8b-instant")
    fake_client = FakeGroqClient(contents)
    return ExtractorService(settings=settings, client=fake_client)  # type: ignore[arg-type]


def override_service(app, service: ExtractorService) -> None:
    # Override the dependency-style getter used by the route
    from backend.api import routes

    routes.extractor_service = service


# 1. Health endpoint
def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "uptime_seconds" in data


# 2. Normal transaction text
def test_extract_normal_transaction(client, app):
    service = make_service(['{"name": "Rahul", "date": "2026-12-15", "amount": 1500}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Rahul paid 1500 rupees on 15 December 2026."})
    assert response.status_code == 200
    assert response.json() == {"name": "Rahul", "date": "2026-12-15", "amount": 1500.0}


# 3. Different date format in text (model normalizes to ISO)
def test_extract_different_date_format(client, app):
    service = make_service(['{"name": "Anita", "date": "2025-01-05", "amount": 2500}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "On 05/01/2025, Anita transferred 2,500 INR."})
    assert response.status_code == 200
    assert response.json() == {"name": "Anita", "date": "2025-01-05", "amount": 2500.0}


# 4. Different sentence structure
def test_extract_different_sentence_structure(client, app):
    service = make_service(['{"name": "John Doe", "date": "2024-03-10", "amount": 99.99}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Payment of $99.99 was received from John Doe on March 10, 2024."})
    assert response.status_code == 200
    assert response.json() == {"name": "John Doe", "date": "2024-03-10", "amount": 99.99}


# 5. Missing name
def test_extract_missing_name(client, app):
    service = make_service(['{"name": null, "date": "2026-12-15", "amount": 1500}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Paid 1500 rupees on 15 December 2026."})
    assert response.status_code == 200
    assert response.json() == {"name": None, "date": "2026-12-15", "amount": 1500.0}


# 6. Missing amount
def test_extract_missing_amount(client, app):
    service = make_service(['{"name": "Rahul", "date": "2026-12-15", "amount": null}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Rahul paid on 15 December 2026."})
    assert response.status_code == 200
    assert response.json() == {"name": "Rahul", "date": "2026-12-15", "amount": None}


# 7. Invalid input (empty/whitespace)
def test_extract_empty_input_returns_422(client):
    response = client.post("/api/extract", json={"text": "   "})
    assert response.status_code == 422


# 8. Unexpected AI response then retry succeeds
def test_extract_retries_once_on_invalid_json(client, app):
    service = make_service([
        "not json at all",
        '{"name": "Priya", "date": "2026-06-01", "amount": 500}',
    ])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Priya sent 500 on 2026-06-01."})
    assert response.status_code == 200
    assert response.json() == {"name": "Priya", "date": "2026-06-01", "amount": 500.0}
    # ensure two LLM calls were made (initial + retry)
    assert len(service.client.chat.completions.calls) == 2


# 9. Unexpected AI response twice -> proper error
def test_extract_fails_after_retry(client, app):
    service = make_service(["not json", "still not json"])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Rahul paid 1500 rupees on 15 December 2026."})
    assert response.status_code == 502
    data = response.json()
    assert "Could not extract valid structured data after retry" in data["detail"]


# 10. Amount as formatted string is coerced
def test_extract_amount_string_is_coerced(client, app):
    service = make_service(['{"name": "Mina", "date": "2026-07-04", "amount": "1,500.50"}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Mina paid 1,500.50 on July 4 2026."})
    assert response.status_code == 200
    assert response.json() == {"name": "Mina", "date": "2026-07-04", "amount": 1500.5}


# 11. Missing date
def test_extract_missing_date(client, app):
    service = make_service(['{"name": "Sam", "date": null, "amount": 300}'])
    override_service(app, service)
    response = client.post("/api/extract", json={"text": "Sam paid 300 rupees."})
    assert response.status_code == 200
    assert response.json() == {"name": "Sam", "date": None, "amount": 300.0}


# 12. Missing API key configuration returns clear error
def test_extract_missing_api_key_returns_500(app):
    # Use a real service instance with no client and empty key
    from backend.api import routes

    routes.extractor_service = ExtractorService(settings=Settings(groq_api_key=""))
    client = TestClient(app)
    response = client.post("/api/extract", json={"text": "Rahul paid 1500 on 2026-12-15."})
    assert response.status_code == 500
    assert "GROQ_API_KEY is not configured" in response.json()["detail"]
