"""Embed everything into the disk cache: jobs, requirement lines, job sentences, profiles, prototypes,
and every example story / eval query (query + evidence sentences), so cache-only mode can serve them."""
import json, sys, time, logging
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.basicConfig(level=logging.WARNING)
from backend.index import Index, DATA
from backend import scoring
from backend.embedder import INSTRUCTIONS
t = time.time(); ix = Index()
texts = [p["story"] for p in ix.profiles]
q = Path(__file__).resolve().parents[2] / "evaluation" / "tuning" / "queries.json"
for f in (q, q.parents[1] / "queries.json"):
    if f.exists():
        texts += [x["text"] for x in json.loads(f.read_text())]
for i, s in enumerate(texts):
    scoring.search(ix, s)
EMP = "Need young energetic candidates below 30 for accounts work in our Pune office. Tally and GST filing, 4 hours a day, desk job."
v = ix.e.embed_docs([EMP]); ix.classify_texts([{"title": "", "description": EMP, "requirements": [], "city": ""}], [EMP], v)
ix.e.embed_queries([EMP], INSTRUCTIONS["reverse"])
print(f"built + warmed {len(texts)} stories in {time.time()-t:.1f}s;", {k: v for k, v in ix.e.info().items() if k != 'calls'})
