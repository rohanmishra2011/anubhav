"""Ranking: semantic similarity + small, transparent adjustments."""
from __future__ import annotations

import time

import numpy as np

from .embedder import INSTRUCTIONS
from .evidence import evidence_pairs, split_sentences
from .index import HUB_ALPHA, Index

PREF_TO_TAG = {"wfh": "work_from_home", "part_time": "part_time", "seated": "seated"}
W_PREF, W_AGE, W_SCAM = 0.05, 0.15, 0.30


def _city_ok(job_city: str, city: str | None) -> bool:
    if not city:
        return True
    return job_city.lower() == city.lower() or job_city.lower() == "remote"


def rank(ix: Index, q_vec: np.ndarray, prefs: dict | None = None, alpha: float | None = None,
         job_vecs: np.ndarray | None = None, prior: np.ndarray | None = None) -> list[dict]:
    prefs = prefs or {}
    alpha = HUB_ALPHA if alpha is None else alpha
    snap_vecs, snap_prior, n = ix.snapshot()
    raw = (snap_vecs if job_vecs is None else job_vecs) @ q_vec
    sem = raw - alpha * (snap_prior if prior is None else prior)
    rows = []
    for i in range(len(raw)):
        j = ix.jobs[i]
        lab = ix.labels[i]
        if prefs.get("wfh") and "work_from_home" not in lab["tags"]:
            continue
        if prefs.get("city") and not _city_ok(j["city"], prefs["city"]):
            continue
        wanted = [t for p, t in PREF_TO_TAG.items() if prefs.get(p)]
        bonus = W_PREF * sum(t in lab["tags"] for t in wanted)
        if prefs.get("city") and j["city"].lower() == prefs["city"].lower():
            bonus += W_PREF
        final = float(sem[i]) + bonus - W_AGE * lab["age_biased"] - W_SCAM * lab["scam"]
        rows.append({"i": i, "raw": float(raw[i]), "semantic": float(sem[i]), "bonus": bonus, "final": final})
    rows.sort(key=lambda r: -r["final"])
    return rows


def search(ix: Index, text: str, prefs: dict | None = None, k: int = 12, with_evidence: bool = True) -> dict:
    t0 = time.time()
    calls0 = ix.e.stats["model_calls"]
    q = ix.e.embed_queries([text], INSTRUCTIONS["search"])[0]
    rows = rank(ix, q, prefs)
    top = rows[:k]
    # Never hide scams silently: a scam that would have made the top k without its penalty
    # is still shown, at the bottom, with a red warning.
    if top:
        kth = top[-1]["final"]
        top += [r for r in rows[k:] if ix.labels[r["i"]]["scam"] and r["final"] + W_SCAM >= kth][:3]
    sents = split_sentences(text) if with_evidence else []
    s_vecs = ix.e.embed_queries(sents, INSTRUCTIONS["evidence"]) if sents else None
    city = (prefs or {}).get("city")
    results = []
    for r in top:
        i = r["i"]; j = ix.jobs[i]; lab = ix.labels[i]
        ev = []
        if sents:
            rt, rv = ix.job_req_slice(i)
            ev = evidence_pairs(sents, s_vecs, rt, rv)
        tags = list(lab["tags"])
        if city and j["city"].lower() == city.lower():
            tags.append("near_home")
        results.append({**public_job(j), "tags": tags, "scam": lab["scam"], "scam_reasons": lab["scam_reasons"],
                        "age_biased": lab["age_biased"], "age_phrase": lab["age_phrase"], "evidence": ev,
                        "scores": {"raw_cosine": round(r["raw"], 4), "hub_prior": round(r["raw"] - r["semantic"], 4), "semantic": round(r["semantic"], 4), "bonus": round(r["bonus"], 3),
                                   "final": round(r["final"], 4), "scam_score": lab["scam_score"],
                                   "age_score": lab["age_score"]}})
    # flagged jobs to the bottom (they are already penalised; make it explicit)
    results.sort(key=lambda x: (x["scam"], -x["scores"]["final"]))
    return {"results": results, "n_sentences": len(sents),
            "model_calls": ix.e.stats["model_calls"] - calls0, "latency_ms": round((time.time() - t0) * 1000)}


def public_job(j: dict) -> dict:
    return {k: v for k, v in j.items() if k != "gold"}


def reverse_search(ix: Index, job_text: str, k: int = 5) -> list[dict]:
    q = ix.e.embed_queries([job_text], INSTRUCTIONS["reverse"])[0]
    sims = ix.profile_vecs @ q
    order = np.argsort(-sims)[:k]
    return [{**ix.profiles[i], "sim": round(float(sims[i]), 4)} for i in order]
