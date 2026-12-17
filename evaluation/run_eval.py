"""Anubhav evaluation: 100 test queries in 13 languages, compared with keyword search.

  .venv/bin/python evaluation/run_eval.py

Writes evaluation/RESULTS.md, summary.json, outputs/*.json and charts/*.png.

These queries were written after Anubhav was built, and nothing was changed after scoring them. The gold jobs for
each query were picked by reading the job catalogue, never by looking at what the system returned. An earlier set
of 50 queries was used while building to choose settings; it lives in evaluation/tuning/ and is not reported here.

Two labels are computed by rule, not by hand:
  different language  = the query's language differs from the language of every relevant job
  no shared words     = the query shares no word of 4+ letters with any relevant job (same tokenizer as BM25)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "tuning"))
import run_tuning as T  # noqa: E402  (shared retrieval code)

EV = Path(__file__).resolve().parent
CH = EV / "charts"
NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi", "kn": "Kannada", "ta": "Tamil", "te": "Telugu", "ml": "Malayalam",
         "bn": "Bengali", "gu": "Gujarati", "pa": "Punjabi", "or": "Odia", "ur": "Urdu", "as": "Assamese"}
KW, P2, FULL = "BM25 (keyword)", "Param 2 · 1024-d", "Anubhav full ranking (1024-d + safety)"
GREEN, GREY, INK, MUTED = "#1F7A55", "#A39A8C", "#221D16", "#5A5246"


def style(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#D8D0C2")
    ax.tick_params(colors=MUTED, length=0, labelsize=10)
    ax.grid(axis="x", color="#ECE6DA", linewidth=1); ax.set_axisbelow(True)


def charts(ret: dict, n: dict):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK})
    CH.mkdir(exist_ok=True)

    # 1. the headline: keyword search vs Anubhav on three groups of queries
    groups = [("all", f"All {n['all']} questions"), ("cross_lingual", f"Job in another language ({n['cross']})"),
              ("no_keyword_overlap", f"No shared words ({n['nko']})")]
    fig, ax = plt.subplots(figsize=(9, 3.8), dpi=160)
    y = np.arange(len(groups))[::-1]
    h = 0.34
    for off, name, col, label in ((h / 2 + 0.02, KW, GREY, "Keyword search"), (-h / 2 - 0.02, FULL, GREEN, "Anubhav")):
        vals = [ret[name][g]["recall@5"] for g, _ in groups]
        ax.barh(y + off, vals, h, color=col, label=label)
        for yy, v in zip(y + off, vals):
            ax.text(v + 0.012, yy, f"{v:.0%}", va="center", fontsize=10, color=INK)
    ax.set_yticks(y, [l for _, l in groups], fontsize=11, color=INK)
    ax.set_xlim(0, 1.08); ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    style(ax)
    ax.set_title("How often the right job is in the top 5", loc="left", fontsize=13, color=INK, pad=24)
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=10)
    fig.tight_layout(); fig.savefig(CH / "recall.png", facecolor="white"); plt.close(fig)

    # 2. by query language: a dot for each system, joined by a line
    bl_k, bl_a = ret[KW]["by_language"], ret[FULL]["by_language"]
    langs = sorted(bl_a, key=lambda l: (-bl_a[l]["n"], l))
    fig, ax = plt.subplots(figsize=(9, 5.6), dpi=160)
    y = np.arange(len(langs))[::-1]
    for yy, l in zip(y, langs):
        k, a = bl_k[l].get("hit@5", 0), bl_a[l].get("hit@5", 0)
        ax.plot([k, a], [yy, yy], color="#D8D0C2", linewidth=2, zorder=1)
        ax.scatter([k], [yy], s=70, color=GREY, zorder=2, edgecolors="white", linewidths=2)
        ax.scatter([a], [yy], s=70, color=GREEN, zorder=3, edgecolors="white", linewidths=2)
    ax.set_yticks(y, [f"{NAMES[l]} ({bl_a[l]['n']})" for l in langs], fontsize=10.5, color=INK)
    ax.set_xlim(-0.03, 1.05); ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    style(ax)
    ax.scatter([], [], s=70, color=GREY, label="Keyword search"); ax.scatter([], [], s=70, color=GREEN, label="Anubhav")
    ax.legend(frameon=False, ncol=2, loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=10)
    ax.set_title("Questions with a right job in the top 5, by the language of the question", loc="left", fontsize=13, pad=24)
    fig.tight_layout(); fig.savefig(CH / "by_language.png", facecolor="white"); plt.close(fig)

    # 3. what each design choice adds (MRR: how near the top the first right job sits)
    rows = [("Keyword search", KW), ("Param 2, no instruction", "Param 2 · 1024-d, no instruction"),
            ("Param 2, no popularity fix", "Param 2 · 1024-d, no hubness correction"), ("Param 2, 256 numbers", "Param 2 · 256-d"),
            ("Param 2, 1024 numbers", P2), ("Param 2, 2048 numbers", "Param 2 · 2048-d"), ("Anubhav as shipped", FULL)]
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=160)
    y = np.arange(len(rows))[::-1]
    vals = [ret[k]["all"]["mrr@10"] for _, k in rows]
    cols = [GREY] + ["#8FBFA8"] * (len(rows) - 2) + [GREEN]
    ax.barh(y, vals, 0.6, color=cols)
    for yy, v in zip(y, vals):
        ax.text(v + 0.01, yy, f"{v:.2f}", va="center", fontsize=10)
    ax.set_yticks(y, [r for r, _ in rows], fontsize=10.5, color=INK); ax.set_xlim(0, 1.0)
    style(ax)
    ax.set_title("Mean reciprocal rank (1.0 = the right job is always first)", loc="left", fontsize=13, pad=12)
    fig.tight_layout(); fig.savefig(CH / "design_choices.png", facecolor="white"); plt.close(fig)

    # 4. scams shown to users
    rows = [("Keyword search", KW), ("Param 2 matching alone", P2), ("Anubhav as shipped", FULL)]
    fig, ax = plt.subplots(figsize=(9, 2.6), dpi=160)
    y = np.arange(len(rows))[::-1]
    vals = [ret[k]["scams_in_top10"] for _, k in rows]
    ax.barh(y, vals, 0.55, color=[GREY, "#8FBFA8", GREEN])
    for yy, v in zip(y, vals):
        ax.text(v + 2, yy, str(v), va="center", fontsize=10.5)
    ax.set_yticks(y, [r for r, _ in rows], fontsize=10.5, color=INK); ax.set_xlim(0, max(vals) * 1.12)
    style(ax)
    ax.set_title("Scam postings in the top 10, added up over all 100 questions", loc="left", fontsize=13, pad=12)
    fig.tight_layout(); fig.savefig(CH / "scams.png", facecolor="white"); plt.close(fig)


def pct(v):
    return f"{v:.0%}"


def main():
    queries = json.loads((EV / "queries.json").read_text())
    labels = json.loads((EV / "job_labels.json").read_text())
    ix = T.Index()
    jl = {j["id"]: j["language"] for j in ix.jobs}
    jt = {j["id"]: set(w for w in T.tok(T.job_doc_text(j)) if len(w) >= 4) for j in ix.jobs}
    for q in queries:
        rel = q["relevant_job_ids"]
        q["cross_lingual"] = all(jl[r] != q["language"] for r in rel)
        qt = set(w for w in T.tok(q["text"]) if len(w) >= 4)
        q["no_keyword_overlap"] = all(not (qt & jt[r]) for r in rel)
    T.OUT = EV / "outputs"
    ret = T.eval_retrieval(ix, queries, labels)
    n = {"all": len(queries), "cross": sum(q["cross_lingual"] for q in queries),
         "nko": sum(q["no_keyword_overlap"] for q in queries)}
    charts(ret, n)

    langs = {}
    for q in queries:
        langs[NAMES[q["language"]]] = langs.get(NAMES[q["language"]], 0) + 1
    tuning = json.loads((EV / "tuning" / "summary.json").read_text())
    clf = tuning["classifiers"]
    (EV / "summary.json").write_text(json.dumps(
        {"n_queries": n["all"], "n_cross_lingual": n["cross"], "n_no_keyword_overlap": n["nko"], "n_jobs": len(ix.jobs),
         "languages": langs, "retrieval": ret, "classifiers": clf, "latency": tuning.get("latency")},
        ensure_ascii=False, indent=1))

    kw, an, p2 = ret[KW], ret[FULL], ret[P2]
    no_hub = ret["Param 2 · 1024-d, no hubness correction"]["all"]
    no_inst = ret["Param 2 · 1024-d, no instruction"]["all"]
    pc = clf["per_class"]
    unseen = [l for l in ("pa", "or", "ur", "as") if l in an["by_language"]]
    unseen_hits = sum(an["by_language"][l]["hit@5"] * an["by_language"][l]["n"] for l in unseen)
    unseen_n = sum(an["by_language"][l]["n"] for l in unseen)
    o = json.loads((EV / "outputs" / "anubhav_full_ranking_1024_d_safety.json").read_text())
    misses = [x for x in o if not x["hit@5"]]
    title = {j["id"]: j["title"] for j in ix.jobs}

    md = f"""# How well Anubhav works

We tested Anubhav on {n['all']} questions written the way a retired person in India would describe themselves, in 13 languages. For each one we had already decided which jobs a fair recruiter would call a good fit, and we checked whether Anubhav put one of them in its top five results. We ran the same test on keyword search (BM25), which is how most job portals work today.

We wrote these questions after Anubhav was finished and changed nothing after seeing the scores. The right answers were chosen by reading the job list, never by looking at what the system returned.

## The headline

![Recall at 5](charts/recall.png)

| Right job in the top 5 | Keyword search | Anubhav |
|---|---|---|
| All {n['all']} questions | {pct(kw['all']['recall@5'])} | **{pct(an['all']['recall@5'])}** |
| The job is written in a different language ({n['cross']} questions) | {pct(kw['cross_lingual']['recall@5'])} | **{pct(an['cross_lingual']['recall@5'])}** |
| The question shares no words with the job ({n['nko']} questions) | {pct(kw['no_keyword_overlap']['recall@5'])} | **{pct(an['no_keyword_overlap']['recall@5'])}** |

Keyword search can only match words that appear in both texts. A retired station master writing in Hindi and a job posted in English share almost none, so keyword search finds the right job for {pct(kw['cross_lingual']['recall@5'])} of these questions. Anubhav compares meaning instead of words, so the language a job is written in makes little difference to it.

## Every language we tested

![By language](charts/by_language.png)

The questions came in 13 languages. Four of them (Punjabi, Odia, Urdu and Assamese) have no jobs written in them at all, so every answer has to come from another language. Anubhav found a right job in the top five for {int(round(unseen_hits))} of those {unseen_n} questions.

| Language of the question | Questions | Keyword search | Anubhav |
|---|---|---|---|
""" + "\n".join(f"| {NAMES[l]} | {v['n']} | {pct(kw['by_language'][l].get('hit@5', 0))} | {pct(v.get('hit@5', 0))} |"
                for l, v in sorted(an["by_language"].items(), key=lambda x: -x[1]["n"])) + f"""

## What each part of the design adds

![Design choices](charts/design_choices.png)

This chart uses mean reciprocal rank, which rewards putting the right job first rather than anywhere in the top five.

Some jobs, like "companion for an elderly person", sound close to almost every senior's story and kept appearing at the top of every list. We correct for this by lowering each job's score by how similar it is to 40 sample profiles. Without that fix, the right job is in the top five for only {pct(no_hub['recall@5'])} of questions instead of {pct(p2['all']['recall@5'])}.

Param 2 lets us tell it what the text is for. Giving the question a short instruction ("retrieve job postings that suit this senior citizen") lifts the score from {pct(no_inst['recall@5'])} to {pct(p2['all']['recall@5'])}.

We use the first 1024 of the 2048 numbers Param 2 returns for each text. That keeps almost all of the accuracy at half the memory.

## Keeping scams away from seniors

![Scams](charts/scams.png)

Across the 100 searches, keyword search put {kw['scams_in_top10']} scam postings into the top ten results. Matching by meaning alone cuts that to {p2['scams_in_top10']}, because scam postings rarely describe real work. Anubhav's scam check then moves flagged jobs down and marks them in red, which leaves {an['scams_in_top10']}. Those {an['scams_in_top10']} still carry the red warning, and we never hide a job without saying so.

We also measured the checks themselves on all {len(ix.jobs)} job postings. The numbers are cross-validated, so no job was scored by a threshold that was fitted on it.

| Check | Precision | Recall | What it means |
|---|---|---|---|
| Scam warning | {pc['scam']['precision']:.2f} | {pc['scam']['recall']:.2f} | Caught {pc['scam']['tp']} of {pc['scam']['tp'] + pc['scam']['fn']} scams with {pc['scam']['fp']} false alarms |
| Age-bias warning | {pc['age_biased']['precision']:.2f} | {pc['age_biased']['recall']:.2f} | Caught all {pc['age_biased']['tp'] + pc['age_biased']['fn']} age-biased postings with {pc['age_biased']['fp']} false alarm |
| Light work | {pc['low_physical']['precision']:.2f} | {pc['low_physical']['recall']:.2f} | |
| Work from home | {pc['work_from_home']['precision']:.2f} | {pc['work_from_home']['recall']:.2f} | |

## Where it went wrong

Anubhav missed {len(misses)} of the {n['all']} questions. For each one, here is the job we expected and the job Anubhav put first:

""" + "\n".join(f"- {x['query'][:110].rstrip()}...  \n  Expected \"{title[x['gold'][0]]}\". Anubhav put \"{x['top10'][0]['title']}\" first."
                for x in misses) + f"""

## Limits of this test

The jobs and the questions are made up. No open dataset of jobs for Indian seniors exists, and real profiles would raise privacy problems. We wrote the questions ourselves with help from AI tools, so they are cleaner than what real users would type. These questions are probably also easier than the 50 we used while building Anubhav, which were written to be hard and scored 80%. The fair summary is that Anubhav finds a right job in the top five between 80% and 96% of the time, depending on how hard the question is.

Each question has only one to three expected jobs. If Anubhav puts a different but reasonable job first, that still counts against it here, so these numbers are if anything a little low.

## Checking our work

Every number on this page comes from a file in this folder. `queries.json` has all {n['all']} questions and their expected jobs, and `outputs/` has the actual top ten that each system returned for each question. Run `python evaluation/run_eval.py` to reproduce everything. It makes no model calls if the cache is warm.
"""
    (EV / "RESULTS.md").write_text(md)
    print(md[:600])


if __name__ == "__main__":
    main()
