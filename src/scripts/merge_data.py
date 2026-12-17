"""Merge data/parts/*.json -> data/jobs.json (no labels) + evaluation/job_labels.json (gold). Validate."""
import json, collections, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]
parts = sorted((R / "src/data/parts").glob("jobs_*.json"))
jobs = [j for p in parts for j in json.loads(p.read_text())]
jobs.sort(key=lambda j: j["id"])
ids = [j["id"] for j in jobs]
dup = [i for i, c in collections.Counter(ids).items() if c > 1]
assert not dup, f"duplicate ids {dup}"
need = ["id", "title", "employer", "description", "requirements", "city", "state", "pay_text", "hours_text", "language", "contact_type", "posted_by_type", "gold"]
for j in jobs:
    miss = [k for k in need if k not in j]
    assert not miss, (j.get("id"), miss)
    assert 2 <= len(j["requirements"]) <= 8, j["id"]
labels = {j["id"]: j["gold"] for j in jobs}
(R / "src/data/jobs.json").write_text(json.dumps([{k: v for k, v in j.items() if k != "gold"} for j in jobs], ensure_ascii=False, indent=1))
(R / "evaluation").mkdir(exist_ok=True)
(R / "evaluation/job_labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=1))
print("jobs:", len(jobs), "from", [p.name for p in parts])
print("languages:", dict(collections.Counter(j["language"] for j in jobs)))
print("scam:", sum(g["is_scam"] for g in labels.values()), "age:", sum(g["is_age_biased"] for g in labels.values()), "heavy:", sum(g["is_heavy"] for g in labels.values()))
print("tags:", dict(collections.Counter(t for g in labels.values() for t in g["tags"])))
q = R / "evaluation/tuning/queries.json"
if q.exists():
    qs = json.loads(q.read_text())
    bad = [(x["id"], r) for x in qs for r in x["relevant_job_ids"] if r not in labels]
    assert not bad, f"unknown relevant ids {bad}"
    print("queries:", len(qs), "langs:", dict(collections.Counter(x["language"] for x in qs)),
          "cross:", sum(x.get("cross_lingual", False) for x in qs), "no_overlap:", sum(x.get("no_keyword_overlap", False) for x in qs))
