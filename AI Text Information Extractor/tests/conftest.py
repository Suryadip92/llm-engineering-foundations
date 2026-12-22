"""Test configuration."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure project root is on sys.path so `backend` package imports work when running pytest.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Provide a dummy API key during tests so config doesn't block unrelated imports.
os.environ.setdefault("GROQ_API_KEY", "test-key")
os.environ.setdefault("GROQ_MODEL", "llama-3.1-8b-instant")
