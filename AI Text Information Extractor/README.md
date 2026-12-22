# AI Text Information Extractor

A full-stack application that extracts structured transaction details (`name`, `date`, and `amount`) from unstructured text using a Groq LLM, validated with Pydantic.

## Features

- FastAPI backend with `POST /api/extract` and `GET /health` endpoints
- Structured LLM output parsing, Pydantic validation, and retry handling
- Lightweight HTML/CSS/JavaScript frontend
- Automated API tests with the Groq API mocked

## Project Structure

```text
backend/     FastAPI application, settings, schemas, API routes, extraction service
frontend/    Static web UI (index.html, css, js)
tests/       API tests (Groq mocked)
.env.example Environment variable template (copy to .env locally)
```

## Getting Started

```bash
pip install -r requirements.txt
cp .env.example .env   # set GROQ_API_KEY in your local .env
python -m uvicorn backend.main:app --reload
```

Serve the frontend with `python -m http.server 5500 --directory frontend` and open `http://127.0.0.1:5500`.

API docs are available at `http://127.0.0.1:8000/docs`.

## Tests

```bash
python -m pytest -q
```

> Keep `.env` and real API credentials out of version control.
