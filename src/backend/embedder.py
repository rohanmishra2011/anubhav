"""The ONLY module in Anubhav that calls an AI model (Param 2 Embedding).

Every embedding goes through Embedder.embed_queries / Embedder.embed_docs.
A SQLite disk cache sits in front of every backend, so repeated texts never
trigger a second model call.

Backends (env EMBED_BACKEND):
  api    - BharatGen event API, OpenAI-style POST /v1/embeddings
  local  - Hugging Face weights bharatgenai/Param2-Embedding-1.4B via transformers
  cache  - cache only; raises on a cache miss (offline demo / eval)
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import threading
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

log = logging.getLogger("anubhav.embedder")

MODEL_ID = "bharatgenai/Param2-Embedding-1.4B"
CACHE_PATH = ROOT / "src" / "data" / "cache" / "embeddings.sqlite"
FULL_DIM = 2048

# Every instruction the product uses. Listed verbatim in the README.
INSTRUCTIONS = {
    "search": "Given a senior citizen's description of their work experience and preferences, retrieve job postings that suit them.",
    "reverse": "Given a job posting, retrieve profiles of senior citizens who could do this job.",
    "evidence": "Retrieve the job requirement that this experience satisfies.",
    "classify": "Classify this job posting.",
}


class CacheMiss(RuntimeError):
    pass


class Embedder:
    def __init__(self, backend: str | None = None, dim: int | None = None):
        self.backend = (backend or os.getenv("EMBED_BACKEND", "api")).lower()
        self.dim = int(dim or os.getenv("EMBED_DIM", 1024))
        self.api_url = os.getenv("BHARATGEN_API_URL", "")
        self.api_key = os.getenv("BHARATGEN_API_KEY") or os.getenv("PARAM_API_KEY", "")
        self.api_model = os.getenv("BHARATGEN_MODEL", "param2-embedding")
        self.batch_size = int(os.getenv("EMBED_BATCH", 32))
        self._lock = threading.Lock()
        path = CACHE_PATH
        if os.getenv("VERCEL"):  # serverless: the bundle is read-only, so work on a copy in /tmp
            import shutil
            path = Path("/tmp/embeddings.sqlite")
            if not path.exists():
                shutil.copy(CACHE_PATH, path)
        else:
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS emb (k TEXT PRIMARY KEY, v BLOB)")
        self._db.commit()
        self._local = None
        self._local_failed = False
        # call log for README / /api/stats
        self.stats = {"model_calls": 0, "texts_embedded": 0, "cache_hits": 0,
                      "cache_misses": 0, "total_latency_s": 0.0, "calls": []}
        # API instruction support is detected on first call
        self._api_supports_instruction: bool | None = None

    # ---------- public API ----------
    def embed_queries(self, texts: list[str], instruction: str) -> np.ndarray:
        return self._embed(texts, instruction)

    def embed_docs(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, "")

    def info(self) -> dict:
        s = dict(self.stats)
        s["calls"] = s["calls"][-20:]
        return {"backend": self.backend, "dim": self.dim, "model": MODEL_ID, **s}

    # ---------- internals ----------
    @staticmethod
    def _key(text: str, instruction: str) -> str:
        # backend-independent; we always store the full 2048-d vector
        return hashlib.sha256(f"{MODEL_ID}|{FULL_DIM}|{instruction}|{text}".encode()).hexdigest()

    def _embed(self, texts: list[str], instruction: str) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), np.float32)
        keys = [self._key(t, instruction) for t in texts]
        out: dict[str, np.ndarray] = {}
        with self._lock:
            for i in range(0, len(keys), 500):
                chunk = keys[i:i + 500]
                q = f"SELECT k, v FROM emb WHERE k IN ({','.join('?' * len(chunk))})"
                for k, v in self._db.execute(q, chunk):
                    out[k] = np.frombuffer(v, dtype=np.float32)
        missing = [(k, t) for k, t in dict(zip(keys, texts)).items() if k not in out]
        self.stats["cache_hits"] += len(texts) - len(missing)
        self.stats["cache_misses"] += len(missing)
        for i in range(0, len(missing), self.batch_size):
            batch = missing[i:i + self.batch_size]
            vecs = self._call_model([t for _, t in batch], instruction)
            with self._lock:
                self._db.executemany("INSERT OR REPLACE INTO emb VALUES (?, ?)",
                                     [(k, v.astype(np.float32).tobytes()) for (k, _), v in zip(batch, vecs)])
                self._db.commit()
            for (k, _), v in zip(batch, vecs):
                out[k] = v.astype(np.float32)
        mat = np.stack([out[k] for k in keys])[:, : self.dim]
        # Matryoshka truncation -> re-normalise
        mat = mat / np.clip(np.linalg.norm(mat, axis=1, keepdims=True), 1e-9, None)
        return mat.astype(np.float32)

    def _call_model(self, texts: list[str], instruction: str) -> np.ndarray:
        t0 = time.time()
        if self.backend == "api":
            vecs = self._call_api(texts, instruction)
        elif self.backend == "local":
            vecs = self._call_local(texts, instruction)
        else:
            raise CacheMiss(f"cache-only mode: {len(texts)} text(s) not in cache, e.g. {texts[0][:60]!r}")
        dt = time.time() - t0
        self.stats["model_calls"] += 1
        self.stats["texts_embedded"] += len(texts)
        self.stats["total_latency_s"] += dt
        self.stats["calls"].append({"backend": self.backend, "batch": len(texts),
                                    "instruction": instruction[:40], "latency_s": round(dt, 3)})
        log.info("model call backend=%s batch=%d latency=%.2fs", self.backend, len(texts), dt)
        return vecs

    # --- api backend ---
    def _call_api(self, texts: list[str], instruction: str) -> np.ndarray:
        import requests

        if not self.api_url or not self.api_key:
            raise RuntimeError("BHARATGEN_API_URL / BHARATGEN_API_KEY not set in .env")
        payload: dict = {"model": self.api_model, "input": texts}
        if instruction and self._api_supports_instruction is not False:
            payload["instruction"] = instruction
        elif instruction:
            # API ignores/rejects the field: fall back to the model's own prompt format
            payload["input"] = [f"Instruct: {instruction}\nQuery: {t}" for t in texts]
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        delay = 1.0
        for attempt in range(6):
            try:
                r = requests.post(self.api_url, headers=headers, json=payload, timeout=30)
            except requests.RequestException as e:
                if attempt == 5:
                    raise
                log.warning("API error %s, retrying in %.0fs", e, delay)
                time.sleep(delay); delay *= 2
                continue
            if r.status_code == 400 and "instruction" in payload:
                # field not accepted: remember and retry with prefixed input
                self._api_supports_instruction = False
                return self._call_api(texts, instruction)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < 5:
                log.warning("API %s, retrying in %.0fs", r.status_code, delay)
                time.sleep(delay); delay *= 2
                continue
            r.raise_for_status()
            data = sorted(r.json()["data"], key=lambda d: d.get("index", 0))
            vecs = np.array([d["embedding"] for d in data], dtype=np.float32)
            vecs /= np.clip(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9, None)
            if "instruction" in payload:
                self._api_supports_instruction = True
            return vecs
        raise RuntimeError("API retries exhausted")

    # --- local backend ---
    def _call_local(self, texts: list[str], instruction: str) -> np.ndarray:
        import torch

        if self._local is None:
            if self._local_failed:
                raise CacheMiss("local model unavailable; cache-only mode")
            try:
                from transformers import AutoModel, AutoTokenizer

                dev = "mps" if torch.backends.mps.is_available() else "cpu"
                dtype = torch.bfloat16 if dev != "cpu" else torch.float32
                token = os.getenv("HF_TOKEN") or None
                tok = AutoTokenizer.from_pretrained(MODEL_ID, trust_remote_code=True, token=token)
                model = AutoModel.from_pretrained(MODEL_ID, trust_remote_code=True, dtype=dtype, token=token).to(dev).eval()
                if dev == "cpu":
                    torch.set_num_threads(max(1, os.cpu_count() or 1))
                self._local = (tok, model)
                log.info("local Param 2 model loaded on %s", dev)
            except Exception as e:  # no token / no access / out of memory -> fall back to cache-only
                log.exception("could not load local model, falling back to cache-only mode: %s", e)
                self._local_failed = True
                self.backend = "cache"
                raise CacheMiss("local model unavailable; cache-only mode") from e
        tok, model = self._local
        with torch.no_grad():
            if instruction:
                v = model.encode(texts, tok, instruction=instruction)
            else:
                v = model.encode(texts, tok)
        v = v.float().cpu().numpy() if hasattr(v, "cpu") else np.asarray(v, dtype=np.float32)
        return v / np.clip(np.linalg.norm(v, axis=1, keepdims=True), 1e-9, None)


_singleton: Embedder | None = None


def get_embedder() -> Embedder:
    global _singleton
    if _singleton is None:
        _singleton = Embedder()
    return _singleton
