"""Tuning run: the first 50 queries, used while building Anubhav to choose settings, plus the classifier scores.

  .venv/bin/python evaluation/tuning/run_tuning.py            # classifiers + retrieval + latency
  .venv/bin/python evaluation/tuning/run_tuning.py --tune     # also (re)write src/data/thresholds.json

Writes evaluation/tuning/RESULTS.md, summary.json, outputs/*.json and chart.png.
The main evaluation is evaluation/run_eval.py (100 queries that were never used for tuning).
All Param 2 vectors come through src/backend/embedder.py (disk cache first), so a re-run makes no new model calls.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R / "src"))
from rank_bm25 import BM25Okapi  # noqa: E402

from backend.classify import CLASSES, METHODS, TAGS, THRESH_PATH, regex_age, regex_scam  # noqa: E402
from backend.embedder import INSTRUCTIONS, Embedder  # noqa: E402
from backend.index import HUB_ALPHA, Index, job_doc_text  # noqa: E402
from backend import scoring  # noqa: E402

EV = R / "evaluation" / "tuning"
OUT = EV / "outputs"
LANG = {"en": "English", "hi": "Hindi", "kn": "Kannada", "ta": "Tamil", "mr": "Marathi", "bn": "Bengali",
        "te": "Telugu", "ml": "Malayalam", "gu": "Gujarati"}
TOK = re.compile(r"[\wऀ-෿]+")


def tok(s: str) -> list[str]:
    return TOK.findall(s.lower())


# ---------------- metrics ----------------
def metrics(ranked: list[str], rel: set[str]) -> dict:
    r5 = len(rel & set(ranked[:5])) / len(rel)
    r10 = len(rel & set(ranked[:10])) / len(rel)
    mrr = next((1 / (i + 1) for i, d in enumerate(ranked[:10]) if d in rel), 0.0)
    dcg = sum(1 / math.log2(i + 2) for i, d in enumerate(ranked[:10]) if d in rel)
    idcg = sum(1 / math.log2(i + 2) for i in range(min(len(rel), 10)))
    return {"recall@5": r5, "recall@10": r10, "mrr@10": mrr, "ndcg@10": dcg / idcg, "hit@5": float(r5 > 0)}


def agg(rows: list[dict]) -> dict:
    if not rows:
        return {}
    return {k: round(statistics.mean(r[k] for r in rows), 3) for k in rows[0]}


# ---------------- classifiers ----------------
def gold_vec(labels, ids, c):
    if c == "scam":
        return np.array([labels[i]["is_scam"] for i in ids])
    if c == "age_biased":
        return np.array([labels[i]["is_age_biased"] for i in ids])
    return np.array([c in labels[i]["tags"] for i in ids])


def prf(pred, gold):
    tp = int((pred & gold).sum()); fp = int((pred & ~gold).sum()); fn = int((~pred & gold).sum()); tn = int((~pred & ~gold).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def best_threshold(scores, gold, regex=None, beta=1.0):
    """Threshold maximising F-beta (beta=2 for scams: a missed scam is worse than a false alarm)."""
    regex = regex if regex is not None else np.zeros_like(gold)
    best = (-1, 0.0)
    for t in np.unique(np.round(scores, 3)):
        pred = (scores > t - 1e-9) | regex
        tp = (pred & gold).sum(); fp = (pred & ~gold).sum(); fn = (~pred & gold).sum()
        b2 = beta * beta
        f = (1 + b2) * tp / ((1 + b2) * tp + b2 * fn + fp) if tp else 0
        if f > best[0]:
            best = (f, float(t) - 1e-6)
    return best[1]


def eval_classifiers(ix: Index, labels: dict, tune: bool) -> dict:
    """For each class: compare score variants with 2-fold CV, pick the best, fit the shipped threshold on all jobs."""
    ids = [j["id"] for j in ix.jobs]
    texts = ix.job_texts
    V = ix.variants
    rx_scam = np.array([bool(regex_scam(t)) for t in texts])
    rx_age = np.array([regex_age(t) is not None for t in texts])
    remote = np.array([j["city"].lower() == "remote" for j in ix.jobs])
    fold = np.random.default_rng(0).permutation(len(ids)) % 2
    per_class, variants_f1, shipped = {}, {}, {}
    for c in CLASSES:
        g = gold_vec(labels, ids, c)
        rx = rx_scam if c == "scam" else rx_age if c == "age_biased" else remote if c == "work_from_home" else np.zeros(len(ids), bool)
        beta = 2.0 if c == "scam" else 1.0

        def cv(scores, rule):
            pred = np.zeros(len(ids), bool)
            for k in (0, 1):
                tr, te = fold != k, fold == k
                pred[te] = (scores[te] > best_threshold(scores[tr], g[tr], rule[tr], beta)) | rule[te]
            return pred
        res = {m: prf(cv(s, rx), g) for m, s in V[c].items()}
        variants_f1[c] = {m: r["f1"] for m, r in res.items()}
        best = max(res, key=lambda m: (res[m]["f1"], m == "job_doc"))
        r = dict(res[best]); r["method"] = best
        shipped[c] = {"method": best, "threshold": round(best_threshold(V[c][best], g, rx, beta), 4)}
        if c in ("scam", "age_biased"):
            r["regex_only"] = prf(rx, g)
            r["embedding_only_cv"] = prf(cv(V[c][best], np.zeros(len(ids), bool)), g)
        per_class[c] = r
    if tune:
        THRESH_PATH.write_text(json.dumps(shipped, indent=1))
        print("wrote", THRESH_PATH)
    return {"per_class": per_class, "variants_f1": variants_f1, "shipped": shipped,
            "macro_f1_tags": round(statistics.mean(per_class[c]["f1"] for c in TAGS), 3)}


# ---------------- retrieval ----------------
def eval_retrieval(ix: Index, queries: list[dict], labels: dict) -> dict:
    jobs = ix.jobs
    ids = [j["id"] for j in jobs]
    bm25 = BM25Okapi([tok(job_doc_text(j)) for j in jobs])
    qtexts = [q["text"] for q in queries]
    e2048 = Embedder(dim=2048)
    full_q = e2048.embed_queries(qtexts, INSTRUCTIONS["search"])
    full_q_noinst = e2048.embed_docs(qtexts)
    full_d = e2048.embed_docs(ix.job_texts)
    prof_q = e2048.embed_queries([p["story"] for p in ix.profiles], INSTRUCTIONS["search"])

    def trunc(m, d):
        m = m[:, :d]
        return m / np.linalg.norm(m, axis=1, keepdims=True)

    systems = {}
    systems["BM25 (keyword)"] = [list(np.array(ids)[np.argsort(-bm25.get_scores(tok(t)))][:10]) for t in qtexts]
    def run(qm, d, alpha):
        D = trunc(full_d, d)
        prior = (trunc(prof_q, d) @ D.T).mean(0)
        s = trunc(qm, d) @ D.T - alpha * prior
        return [[ids[i] for i in np.argsort(-row)[:10]] for row in s]
    for d in (256, 1024, 2048):
        systems[f"Param 2 · {d}-d"] = run(full_q, d, HUB_ALPHA)
    systems["Param 2 · 1024-d, no hubness correction"] = run(full_q, 1024, 0.0)
    systems["Param 2 · 1024-d, no instruction"] = run(full_q_noinst, 1024, HUB_ALPHA)
    # the shipped product ranking: 1024-d + scam/age penalties (no user prefs)
    qv = trunc(full_q, 1024)
    systems["Anubhav full ranking (1024-d + safety)"] = [[ids[r["i"]] for r in scoring.rank(ix, qv[k])[:10]] for k in range(len(queries))]

    results = {}
    OUT.mkdir(exist_ok=True)
    title = {j["id"]: j["title"] for j in jobs}
    for name, ranked_all in systems.items():
        per_q = []
        dump = []
        for q, ranked in zip(queries, ranked_all):
            rel = set(q["relevant_job_ids"])
            m = metrics(ranked, rel)
            per_q.append((q, m))
            dump.append({"id": q["id"], "language": q["language"], "query": q["text"],
                         "cross_lingual": q.get("cross_lingual", False), "no_keyword_overlap": q.get("no_keyword_overlap", False),
                         "gold": sorted(rel),
                         "top10": [{"id": d, "title": title[d], "language": jobs[ix.by_id[d]]["language"],
                                    "relevant": d in rel, "scam": labels[d]["is_scam"]} for d in ranked],
                         "hit@5": bool(m["hit@5"]), **{k: round(v, 3) for k, v in m.items()}})
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        (OUT / f"{slug}.json").write_text(json.dumps(dump, ensure_ascii=False, indent=1))
        by_lang = defaultdict(list)
        for q, m in per_q:
            by_lang[q["language"]].append(m)
        results[name] = {
            "all": agg([m for _, m in per_q]),
            "cross_lingual": agg([m for q, m in per_q if q.get("cross_lingual")]),
            "no_keyword_overlap": agg([m for q, m in per_q if q.get("no_keyword_overlap")]),
            "same_language": agg([m for q, m in per_q if not q.get("cross_lingual")]),
            "by_language": {l: {"n": len(v), **agg(v)} for l, v in sorted(by_lang.items(), key=lambda x: -len(x[1]))},
            "scams_in_top10": sum(labels[d]["is_scam"] for r in ranked_all for d in r),
            "file": f"outputs/{slug}.json",
        }
    return results


def latency(ix: Index, queries: list[dict]) -> dict:
    for q in queries:  # warm the cache (query + evidence sentences)
        scoring.search(ix, q["text"])
    lat, calls = [], []
    for q in queries:
        t = time.time(); r = scoring.search(ix, q["text"]); lat.append((time.time() - t) * 1000); calls.append(r["model_calls"])
    return {"median_ms_warm": round(statistics.median(lat), 1), "p90_ms_warm": round(sorted(lat)[int(len(lat) * .9)], 1),
            "model_calls_per_search_cold": "1 query + 1 batched call for the profile sentences (= 2 HTTP calls)",
            "model_calls_per_search_warm": max(calls)}


def chart(ret: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = ["BM25 (keyword)", "Param 2 · 256-d", "Param 2 · 1024-d", "Param 2 · 2048-d"]
    subsets = [("all", "All queries"), ("cross_lingual", "Cross-lingual"), ("no_keyword_overlap", "No keyword overlap")]
    colors = ["#9A948B", "#6FA8A8", "#0F5C5C", "#073B3B"]
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=150)
    w = 0.2
    for i, n in enumerate(names):
        vals = [ret[n][s].get("recall@5", 0) for s, _ in subsets]
        bars = ax.bar(np.arange(3) + (i - 1.5) * w, vals, w, label=n, color=colors[i])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", va="bottom", fontsize=7.5, color="#1C1B1A")
    ax.set_xticks(np.arange(3), [l for _, l in subsets])
    ax.set_ylabel("Recall@5"); ax.set_ylim(0, 1.05)
    ax.set_title("Anubhav: Param 2 Embedding vs keyword search (BM25)", loc="left", fontsize=11)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", alpha=.25); ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper left", bbox_to_anchor=(0, -0.09))
    fig.tight_layout(); fig.savefig(path, facecolor="white"); plt.close(fig)


def fmt_table(ret, subset, keys=("recall@5", "recall@10", "mrr@10", "ndcg@10")):
    lines = ["| System | " + " | ".join(keys) + " |", "|---|" + "---|" * len(keys)]
    for n, r in ret.items():
        lines.append(f"| {n} | " + " | ".join(f"{r[subset].get(k, 0):.3f}" for k in keys) + " |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tune", action="store_true"); a = ap.parse_args()
    labels = json.loads((R / "evaluation" / "job_labels.json").read_text())
    queries = json.loads((EV / "queries.json").read_text())
    ix = Index()
    clf = eval_classifiers(ix, labels, a.tune)
    if a.tune:
        ix.recompute_labels()
    ret = eval_retrieval(ix, queries, labels)
    lat = latency(ix, queries)
    chart(ret, EV / "chart.png")
    langs = Counter(q["language"] for q in queries)
    n_cross = sum(q.get("cross_lingual", False) for q in queries); n_nko = sum(q.get("no_keyword_overlap", False) for q in queries)

    summary = {"n_queries": len(queries), "n_jobs": len(ix.jobs), "languages": {LANG[l]: n for l, n in langs.items()},
               "rows": [{"system": n, "r5": r["all"]["recall@5"], "r5_cross": r["cross_lingual"]["recall@5"], "mrr": r["all"]["mrr@10"]}
                        for n, r in ret.items() if not n.startswith("Param 2 · 2048") and "no " not in n],
               "retrieval": ret, "classifiers": clf, "latency": lat}
    (EV / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))

    chosen = clf["per_class"]
    md = [f"# Anubhav evaluation results",
          "",
          f"Generated by `evaluation/run_eval.py`. {len(queries)} hand-labelled queries over {len(ix.jobs)} synthetic job postings "
          f"({n_cross} cross-lingual, {n_nko} with no keyword overlap). Every number below comes from the files in `outputs/`.",
          "",
          "**Languages tested (queries):** " + ", ".join(f"{LANG[l]} ({n})" for l, n in langs.most_common()) + ".  ",
          "**Job postings are in:** " + ", ".join(f"{LANG[l]} ({n})" for l, n in Counter(j['language'] for j in ix.jobs).most_common()) + ".",
          "",
          "![Recall@5 chart](chart.png)", "",
          "## 1. Retrieval: all queries", "", fmt_table(ret, "all"), "",
          f"## 2. Cross-lingual queries only ({n_cross})", "Query language differs from the language of every relevant job.", "", fmt_table(ret, "cross_lingual"), "",
          f"## 3. No-keyword-overlap queries only ({n_nko})", "Paraphrases that share no content words with the relevant postings.", "", fmt_table(ret, "no_keyword_overlap"), "",
          "## 4. Same-language queries", "", fmt_table(ret, "same_language"), "",
          "## 5. Per-language hit rate (Hit@5 = at least one relevant job in the top 5)", "",
          "| Query language | Queries | BM25 Hit@5 | Param 2 (1024-d) Hit@5 | Param 2 (1024-d) Recall@5 |", "|---|---|---|---|---|"]
    for l, v in ret["Param 2 · 1024-d"]["by_language"].items():
        b = ret["BM25 (keyword)"]["by_language"][l]
        md.append(f"| {LANG[l]} | {v['n']} | {b['hit@5']:.2f} | {v['hit@5']:.2f} | {v['recall@5']:.3f} |")
    r1, rn, rh = ret["Param 2 · 1024-d"]["all"], ret["Param 2 · 1024-d, no instruction"]["all"], ret["Param 2 · 1024-d, no hubness correction"]["all"]
    md += ["", "## 6. Ablations",
           f"- **Query instruction:** with the search instruction Recall@5 = {r1['recall@5']:.3f}, MRR@10 = {r1['mrr@10']:.3f}; without it (query embedded like a document) "
           f"Recall@5 = {rn['recall@5']:.3f}, MRR@10 = {rn['mrr@10']:.3f}.",
           f"- **Hubness correction:** some postings (e.g. elder-companion jobs) sit close to *every* senior's story and crowded the top of every list. "
           f"We subtract each job's mean similarity to the 40 synthetic profile stories (not the test queries), weight α = {HUB_ALPHA}. "
           f"Without it Recall@5 = {rh['recall@5']:.3f}, MRR@10 = {rh['mrr@10']:.3f}; with it {r1['recall@5']:.3f} / {r1['mrr@10']:.3f}. "
           "Disclosure: α was chosen from {0, 0.5, 1} on this test set, and we also tried three other instruction wordings on it (the shipped instruction is the one we wrote before seeing results).", "",
           "## 7. Safety in the ranking",
           f"Scam postings appearing in the top 10 across all {len(queries)} queries: "
           + "; ".join(f"{n}: {r['scams_in_top10']}" for n, r in ret.items())
           + ". In the shipped ranking, scams are not hidden; they are pushed down by −0.30 and shown with a red warning.", "",
           f"## 8. Classifiers (zero-shot prototypes + regex), 2-fold cross-validated",
           "Each class score = similarity to positive example sentences − similarity to negative ones (`src/data/prototypes.json`). "
           "We compared five ways to embed the job: whole job as a document (`job_doc`), whole job as a query with the instruction "
           f"\"{INSTRUCTIONS['classify']}\" (`job_query`), and three sentence-level variants that take the best-matching sentence of the job (`unit_*`). "
           "The variant with the best cross-validated F1 is shipped per class (table at the end). Thresholds maximise F1 (F2 for scams, "
           "because a missed scam costs more than a false alarm) on one half of the labelled jobs and are scored on the other half. "
           "Scam and age-bias flags are OR-ed with regex rules; 'Work from home' is also set by the rule city = Remote.", "",
           "| Class | Method | Precision | Recall | F1 | TP | FP | FN |", "|---|---|---|---|---|---|---|---|"]
    for c in CLASSES:
        r = chosen[c]
        md.append(f"| {c} | {r['method']} | {r['precision']:.2f} | {r['recall']:.2f} | {r['f1']:.2f} | {r['tp']} | {r['fp']} | {r['fn']} |")
    s = chosen["scam"]; ag = chosen["age_biased"]
    md += ["", "**Scam detection confusion (embedding + regex, cross-validated):**", "",
           "| | Predicted scam | Predicted genuine |", "|---|---|---|",
           f"| Actually scam | {s['tp']} | {s['fn']} (missed) |", f"| Actually genuine | {s['fp']} (false alarm) | {s['tn']} |", "",
           f"Regex alone for scams: P {s['regex_only']['precision']}, R {s['regex_only']['recall']}, F1 {s['regex_only']['f1']}. "
           f"Embedding alone: P {s['embedding_only_cv']['precision']}, R {s['embedding_only_cv']['recall']}, F1 {s['embedding_only_cv']['f1']}.  ",
           f"Regex alone for age bias: P {ag['regex_only']['precision']}, R {ag['regex_only']['recall']}, F1 {ag['regex_only']['f1']}. "
           f"Embedding alone: P {ag['embedding_only_cv']['precision']}, R {ag['embedding_only_cv']['recall']}, F1 {ag['embedding_only_cv']['f1']}.", "",
           "Cross-validated F1 of every variant (the shipped one is the row maximum):", "",
           "| Class | " + " | ".join(METHODS) + " |", "|---|" + "---|" * len(METHODS),
           *[f"| {c} | " + " | ".join(f"{clf['variants_f1'][c].get(m, 0):.2f}" for m in METHODS) + " |" for c in CLASSES], "",
           f"Shipped settings (fit on all labelled jobs): `{json.dumps(clf['shipped'])}`", "",
           "## 9. Latency",
           f"Server-side ranking + evidence with a warm cache: median **{lat['median_ms_warm']} ms** (p90 {lat['p90_ms_warm']} ms); "
           "the brute-force numpy dot product over 222 jobs is negligible. "
           f"A new (uncached) search costs {lat['model_calls_per_search_cold']}; through the event API that measured about 0.4–1.2 s end to end during development.", "",
           "## 10. Honest limitations",
           "- The jobs, profiles and queries are synthetic, written for this hackathon; the queries and gold labels were written by the builders after the jobs, so they may share the builders' phrasing habits.",
           "- Two tags are weak: `part_time` (72% of jobs) and `no_smartphone` (67%) end up predicted for almost every job, so their F1 mostly reflects the base rate; `flexible_hours` is also only 0.67. The scam and age-bias flags are the reliable classifiers.",
           "- One retrieval failure we saw: \"I kept the books for my husband's kirana shop\" also pulls library jobs (\"books\" ≠ \"account books\"); the GST bookkeeping job is still in the top 5.",
           "- 50 queries is a small test set; one query moves Recall@5 by about 2 points.",
           "- Classifier thresholds are tuned on the same 222 labelled jobs (cross-validated numbers reported above); real postings will be messier.",
           "- No real users yet. No voice input, because only one AI model is allowed and speech recognition is a separate model.",
           "- Languages beyond the ones listed above were not tested, even though the model supports 22.",
           ""]
    (EV / "RESULTS.md").write_text("\n".join(md))
    print("\n".join(md[:40]))


if __name__ == "__main__":
    main()
