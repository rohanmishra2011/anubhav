"""Vercel entry point: the same FastAPI app, in cache-only mode (see README, "Live demo")."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
os.environ.setdefault("EMBED_BACKEND", "cache")

from backend.main import app  # noqa: E402,F401
