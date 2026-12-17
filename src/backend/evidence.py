"""'Why this fits you': align profile sentences with job requirement lines using embeddings only."""
from __future__ import annotations

import re

import numpy as np

SPLIT = re.compile(r"(?<=[.?!।॥|])\s+|\n+|[।॥|]")
EVIDENCE_MIN_SIM = 0.52  # chosen by inspecting pairs for the demo stories: below ~0.5 pairs stop making sense


def split_sentences(text: str) -> list[str]:
    parts = [p.strip(" ,;:-") for p in SPLIT.split(text or "")]
    out = []
    for p in parts:
        if len(p) < 8:
            continue
        # very long run-on sentences: split on commas
        if len(p) > 220:
            out += [q.strip() for q in p.split(",") if len(q.strip()) >= 8]
        else:
            out.append(p)
    return out[:12]


def evidence_pairs(sent_texts: list[str], sent_vecs: np.ndarray, req_texts: list[str],
                   req_vecs: np.ndarray, top: int = 3, min_sim: float = EVIDENCE_MIN_SIM) -> list[dict]:
    if not len(sent_texts) or not len(req_texts):
        return []
    sims = sent_vecs @ req_vecs.T  # (S, R)
    pairs, used_s, used_r = [], set(), set()
    for flat in np.argsort(-sims, axis=None):
        s, r = divmod(int(flat), sims.shape[1])
        if sims[s, r] < min_sim or len(pairs) >= top:
            break
        if s in used_s or r in used_r:
            continue
        used_s.add(s); used_r.add(r)
        pairs.append({"you_said": sent_texts[s], "job_needs": req_texts[r], "req_index": r,
                      "sim": round(float(sims[s, r]), 3)})
    return pairs
