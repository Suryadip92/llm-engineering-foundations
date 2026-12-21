# LLM Engineering Foundations

A small FastAPI project with a health check endpoint.

## Project Structure

- `main.py` — FastAPI application with the `/health` endpoint
- `requirements.txt` — Python dependencies
- `.gitignore` — files to keep out of Git

## Health Check Endpoint

`GET /health` returns the service status, current UTC timestamp, and uptime in seconds.

Example response:

```json
{
  "status": "healthy",
  "timestamp": "2026-12-22T10:00:00.000000+00:00",
  "uptime_seconds": 1.23
}
```

## Setup

Install the dependencies:

```bash
pip install -r requirements.txt
```

Run the app:

```bash
python main.py
```

Or use uvicorn directly:

```bash
uvicorn main:app --reload
```

Then open:

- Health check: http://127.0.0.1:8000/health
- Interactive API docs: http://127.0.0.1:8000/docs
