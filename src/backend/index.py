"""In-memory index: jobs, requirement lines, profiles and prototypes, all embedded with Param 2.

~220 jobs x 1024 floats fits in memory; brute-force dot product with numpy.
(FAISS / pgvector is the scale-up path.)
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path

import numpy as np

from .classify import CLASSES, TAGS, PrototypeClassifier, load_thresholds, regex_age, regex_scam
from .evidence import split_sentences
from .embedder import INSTRUCTIONS, Embedder, get_embedder

DATA = Path(__file__).resolve().parents[1] / "data"
HUB_ALPHA = float(os.getenv("HUB_ALPHA", 1.0))
log = logging.getLogger("anubhav.index")



def job_doc_text(j: dict) -> str:
    return "\n".join([j["title"], j["employer"], j["description"], *j["requirements"],
                      j.get("hours_text", ""), j.get("pay_text", "")])


class Index:
    def __init__(self, embedder: Embedder | None = None, jobs_path: Path = DATA / "jobs.json"):
        self.e = embedder or get_embedder()
        self.lock = threading.Lock()
        t0 = time.time()
        self.jobs: list[dict] = json.loads(jobs_path.read_text())
        self.by_id = {j["id"]: i for i, j in enumerate(self.jobs)}
        self.profiles: list[dict] = json.loads((DATA / "profiles.json").read_text())
        self.protos: dict = json.loads((DATA / "prototypes.json").read_text())

        self.job_texts = [job_doc_text(j) for j in self.jobs]
        self.job_vecs = self.e.embed_docs(self.job_texts)
        # requirement lines, flattened
        self.req_texts, self.req_owner = [], []
        for i, j in enumerate(self.jobs):
            for r in j["requirements"]:
                self.req_texts.append(r); self.req_owner.append(i)
        self.req_vecs = self.e.embed_docs(self.req_texts)
        self.req_owner = np.array(self.req_owner)
        self.profile_vecs = self.e.embed_docs([p["story"] for p in self.profiles])
        # Hubness correction: some jobs (e.g. "elder companion") are close to *every* senior's story.
        # job_prior = mean similarity of each job to the 40 synthetic profile stories, embedded as search queries.
        # Ranking uses sim(query, job) - HUB_ALPHA * job_prior. (Profiles are separate from the evaluation queries.)
        self.profile_qvecs = self.e.embed_queries([p["story"] for p in self.profiles], INSTRUCTIONS["search"])
        self.job_prior = (self.profile_qvecs @ self.job_vecs.T).mean(0)

        self.clf = PrototypeClassifier(self.protos, self.e)
        self.recompute_labels()
        log.info("index ready: %d jobs, %d req lines, %d profiles in %.1fs",
                 len(self.jobs), len(self.req_texts), len(self.profiles), time.time() - t0)

    @staticmethod
    def job_units(j: dict) -> list[str]:
        return [j["title"], *split_sentences(j["description"]), *j["requirements"], j.get("hours_text", ""), j.get("pay_text", "")]

    def classify_texts(self, jobs: list[dict], texts: list[str], doc_vecs: np.ndarray, need_query: bool = True) -> dict:
        """All classifier score variants for the given jobs (see classify.PrototypeClassifier)."""
        units, owner = [], []
        for i, j in enumerate(jobs):
            u = [x for x in self.job_units(j) if x and x.strip()]
            units += u; owner += [i] * len(u)
        uv = self.e.embed_docs(units)
        qv = self.e.embed_queries(texts, INSTRUCTIONS["classify"]) if need_query else None
        return self.clf.scores(doc_vecs, qv, uv, np.array(owner))

    def pick(self, variants: dict, i: int) -> dict:
        return {c: float(variants[c].get(self.thresh[c]["method"], variants[c]["job_doc"])[i]) for c in CLASSES}

    def recompute_labels(self):
        self.thresh = load_thresholds()
        self.variants = self.classify_texts(self.jobs, self.job_texts, self.job_vecs, need_query=True)
        self.labels = [self.label_job(self.jobs[i], self.job_texts[i], self.pick(self.variants, i)) for i in range(len(self.jobs))]

    def label_job(self, j: dict | None, text: str, s: dict) -> dict:
        tags = [t for t in TAGS if s[t] > self.thresh[t]["threshold"]]
        # simple rule: a job located in "Remote" is work from home
        if j is not None and j.get("city", "").lower() == "remote" and "work_from_home" not in tags:
            tags.append("work_from_home")
        scam_reasons = regex_scam(text)
        scam = s["scam"] > self.thresh["scam"]["threshold"] or len(scam_reasons) >= 1
        age_phrase = regex_age(text)
        age = age_phrase is not None or s["age_biased"] > self.thresh["age_biased"]["threshold"]
        return {"tags": tags, "scam": bool(scam), "scam_reasons": scam_reasons,
                "scam_score": round(s["scam"] - self.thresh["scam"]["threshold"], 3), "age_biased": bool(age),
                "age_phrase": age_phrase, "age_score": round(s["age_biased"] - self.thresh["age_biased"]["threshold"], 3),
                "raw": {k: round(v, 3) for k, v in s.items()}}

    def add_job(self, j: dict) -> dict:
        """Add an employer-published job to the live index (4 small embedding calls, see README)."""
        text = job_doc_text(j)
        v = self.e.embed_docs([text])
        rv = self.e.embed_docs(j["requirements"]) if j["requirements"] else np.zeros((0, self.job_vecs.shape[1]), np.float32)
        variants = self.classify_texts([j], [text], v, need_query=False)
        lab = self.label_job(j, text, self.pick(variants, 0))
        prior = float((self.profile_qvecs @ v[0]).mean())
        with self.lock:
            i = len(self.jobs)
            self.jobs.append(j); self.by_id[j["id"]] = i; self.job_texts.append(text); self.labels.append(lab)
            self.req_texts += list(j["requirements"])
            self.req_owner = np.concatenate([self.req_owner, np.full(len(j["requirements"]), i)])
            self.req_vecs = np.vstack([self.req_vecs, rv])
            self.job_prior = np.append(self.job_prior, prior)
            self.job_vecs = np.vstack([self.job_vecs, v])
        return lab

    def snapshot(self):
        with self.lock:
            return self.job_vecs, self.job_prior, len(self.jobs)

    def job_req_slice(self, i: int):
        idx = np.where(self.req_owner == i)[0]
        return [self.req_texts[k] for k in idx], self.req_vecs[idx]
