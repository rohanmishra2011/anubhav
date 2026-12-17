"""Smoke test: one Hindi query vs a Hindi doc, an English doc, and an unrelated doc."""
import sys, time, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.embedder import Embedder, INSTRUCTIONS  # noqa: E402

e = Embedder()
print("backend:", e.backend, "dim:", e.dim, "url:", e.api_url)
q = "मैंने 30 साल स्टेशन पर स्टाफ और टिकट का हिसाब संभाला"
docs = [
    "रेलवे स्टेशन पर टिकट काउंटर और कर्मचारियों की देखरेख के लिए पर्यवेक्षक चाहिए",
    "Part-time operations supervisor, logistics hub: supervise staff and reconcile daily cash and tickets",
    "Pay Rs 1500 registration and earn 40000 per month from home by liking YouTube videos",
]
t = time.time()
qv = e.embed_queries([q], INSTRUCTIONS["search"])
dv = e.embed_docs(docs)
print(f"took {time.time()-t:.2f}s, shapes {qv.shape} {dv.shape}")
for d, s in zip(docs, (dv @ qv[0])):
    print(f"{s:.4f}  {d[:70]}")
print("instruction field accepted by API:", e._api_supports_instruction)
print(json.dumps(e.info()["calls"], indent=1))
