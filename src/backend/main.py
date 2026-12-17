"""Anubhav API + static frontend.  Run:  uvicorn backend.main:app --app-dir src"""
from __future__ import annotations

import logging
import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import accounts
from .classify import CLASSES
from .embedder import CacheMiss, get_embedder
from .index import Index
from .scoring import public_job, reverse_search, search

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
FRONT = Path(__file__).resolve().parents[1] / "frontend"

app = FastAPI(title="Anubhav")


@app.middleware("http")
async def no_stale_assets(request, call_next):
    resp = await call_next(request)
    if not request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-cache"  # always revalidate html/css/js so demo updates show up
    return resp
STATE: dict = {"ix": None, "error": None}


def _load():
    try:
        x = Index()
        for j in accounts.posted_jobs():  # jobs published by employers survive restarts
            try:
                x.add_job(j)
            except Exception:
                logging.exception("could not re-index posted job %s", j.get("id"))
        STATE["ix"] = x
        e = get_embedder()
        if e.backend == "local":  # load the model once at startup so the first new query is not slow
            try:
                e._call_local(["warm up"], "")
            except Exception:
                pass
    except Exception as e:  # surfaced on /api/health
        logging.exception("index load failed")
        STATE["error"] = repr(e)


if os.getenv("VERCEL"):  # serverless: load before the first request instead of in the background
    _load()
else:
    threading.Thread(target=_load, daemon=True).start()


def ix() -> Index:
    if STATE["ix"] is None:
        raise HTTPException(503, detail="Waking up, about 1 minute" if not STATE["error"] else STATE["error"])
    return STATE["ix"]


class Prefs(BaseModel):
    wfh: bool = False
    part_time: bool = False
    seated: bool = False
    city: str | None = None


class SearchReq(BaseModel):
    text: str
    lang_ui: str = "en"
    prefs: Prefs = Prefs()
    k: int = 12


class EmployerReq(BaseModel):
    job_text: str


NEUTRAL = ("Try neutral wording such as \"Experienced candidates of any age welcome\" "
           "or describe the actual task, e.g. \"must be comfortable walking 2 km\".")


@app.get("/api/health")
def health():
    return {"ready": STATE["ix"] is not None, "error": STATE["error"], "backend": get_embedder().backend}


@app.get("/api/stats")
def stats():
    return get_embedder().info()


@app.post("/api/search")
def api_search(req: SearchReq, request: Request):
    if not req.text.strip():
        raise HTTPException(400, "empty text")
    try:
        out = search(ix(), req.text.strip(), req.prefs.model_dump(), k=max(1, min(req.k, 30)))
        u = current_user(request)
        if u and u.get("role") == "seeker":  # an account remembers your story
            accounts.set_profile(u["id"], req.text.strip(), req.prefs.model_dump(), req.lang_ui)
        return out
    except CacheMiss:
        raise HTTPException(409, "This demo is running offline. Please use one of the example stories.")


@app.get("/api/jobs")
def api_jobs():
    """Every job with its tags and safety flags, for the Browse page. No model call: labels were computed at start-up."""
    x = ix()
    out = []
    for i, j in enumerate(x.jobs):
        lab = x.labels[i]
        out.append({**public_job(j), "tags": lab["tags"], "scam": lab["scam"], "scam_reasons": lab.get("scam_reasons", []),
                    "age_biased": lab["age_biased"], "age_phrase": lab.get("age_phrase")})
    return out


@app.get("/api/jobs/{job_id}")
def api_job(job_id: str):
    x = ix()
    if job_id not in x.by_id:
        raise HTTPException(404)
    i = x.by_id[job_id]
    return {**public_job(x.jobs[i]), **{k: v for k, v in x.labels[i].items() if k != "raw"}}


@app.post("/api/employer/analyze")
def api_employer(req: EmployerReq):
    x = ix()
    text = req.job_text.strip()
    if len(text) < 15:
        return {"tags": [], "scam": False, "age_biased": False, "profiles": []}
    try:
        v = x.e.embed_docs([text])
        pseudo = {"title": "", "description": text, "requirements": [], "city": ""}
        variants = x.classify_texts([pseudo], [text], v, need_query=any(x.thresh[c]["method"] == "job_query" for c in CLASSES))
        lab = x.label_job(None, text, x.pick(variants, 0))
        profiles = reverse_search(x, text, k=5)
    except CacheMiss:
        raise HTTPException(409, "This demo is running offline. Please use the example posting.")
    return {"tags": lab["tags"], "scam": lab["scam"], "scam_reasons": lab["scam_reasons"],
            "age_biased": lab["age_biased"], "age_phrase": lab["age_phrase"],
            "age_suggestion": NEUTRAL if lab["age_biased"] else None,
            "profiles": [{k: p[k] for k in ("id", "name", "age", "city", "language", "story", "sim")} for p in profiles]}


# ---------------- accounts (optional; nothing requires one) ----------------
class RegisterReq(BaseModel):
    name: str
    phone: str
    pin: str
    role: str = "seeker"
    city: str | None = None


class LoginReq(BaseModel):
    phone: str
    pin: str


class SaveReq(BaseModel):
    job: dict


class PostJobReq(BaseModel):
    title: str
    description: str
    requirements: list[str] = []
    city: str
    pay_text: str = ""
    hours_text: str = ""
    contact_type: str = "phone"


def current_user(request: Request) -> dict | None:
    return accounts.from_token(request.cookies.get(accounts.COOKIE))


def need_user(request: Request) -> dict:
    u = current_user(request)
    if not u:
        raise HTTPException(401, "Please sign in first.")
    return u


def _set_cookie(request: Request, resp: Response, token: str):
    https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    resp.set_cookie(accounts.COOKIE, token, max_age=60 * 60 * 24 * 90, httponly=True,
                    secure=https, samesite="none" if https else "lax")


def _me(u: dict) -> dict:
    return {"user": u, "profile": accounts.get_profile(u["id"]), "saved": accounts.list_saved(u["id"]),
            "posted": accounts.posted_jobs(u["id"]) if u["role"] == "employer" else []}


@app.post("/api/auth/register")
def api_register(req: RegisterReq, request: Request, response: Response):
    try:
        u, tok = accounts.register(req.name, req.phone, req.pin, req.role, req.city)
    except accounts.AuthError as e:
        raise HTTPException(400, str(e))
    _set_cookie(request, response, tok)
    return _me(u)


@app.post("/api/auth/login")
def api_login(req: LoginReq, request: Request, response: Response):
    try:
        u, tok = accounts.login(req.phone, req.pin)
    except accounts.AuthError as e:
        raise HTTPException(400, str(e))
    _set_cookie(request, response, tok)
    return _me(u)


@app.post("/api/auth/logout")
def api_logout(request: Request, response: Response):
    accounts.logout(request.cookies.get(accounts.COOKIE))
    response.delete_cookie(accounts.COOKIE)
    return {"ok": True}


@app.delete("/api/me")
def api_delete_me(request: Request, response: Response):
    accounts.delete_account(need_user(request)["id"])
    response.delete_cookie(accounts.COOKIE)
    return {"ok": True}


@app.get("/api/me")
def api_me(request: Request):
    u = current_user(request)
    return _me(u) if u else {"user": None}


@app.post("/api/me/saved")
def api_save(req: SaveReq, request: Request):
    u = need_user(request)
    if "id" not in req.job:
        raise HTTPException(400)
    accounts.save_job(u["id"], req.job)
    return {"ok": True}


@app.delete("/api/me/saved/{job_id}")
def api_unsave(job_id: str, request: Request):
    accounts.unsave_job(need_user(request)["id"], job_id)
    return {"ok": True}


@app.post("/api/employer/jobs")
def api_post_job(req: PostJobReq, request: Request):
    """Publish a job: it is embedded and added to the live index, so seekers find it immediately."""
    u = need_user(request)
    if u["role"] != "employer":
        raise HTTPException(403, "Only employer accounts can publish jobs.")
    title, desc = req.title.strip()[:150], req.description.strip()[:3000]
    if len(title) < 3 or len(desc) < 20:
        raise HTTPException(400, "Please add a title and a few lines about the work.")
    reqs = [r.strip()[:200] for r in req.requirements if r.strip()][:8]
    if not reqs:  # use the description's sentences as requirement lines
        from .evidence import split_sentences
        reqs = split_sentences(desc)[:6] or [desc[:200]]
    job = {"id": accounts.next_job_id(), "title": title, "employer": u["name"], "description": desc,
           "requirements": reqs, "city": req.city.strip()[:60] or "Remote", "state": "",
           "pay_text": req.pay_text.strip()[:80], "hours_text": req.hours_text.strip()[:80],
           "language": accounts.script_language(title + " " + desc), "contact_type": req.contact_type,
           "posted_by_type": "company", "posted_by_user": True}
    try:
        lab = ix().add_job(job)
    except CacheMiss:
        raise HTTPException(409, "Publishing new jobs needs the live model, which this offline demo does not have.")
    accounts.add_posted(u["id"], job)
    return {"job": job, "tags": lab["tags"], "scam": lab["scam"], "age_biased": lab["age_biased"], "age_phrase": lab["age_phrase"]}


# An extra English example (not one of the 40 profiles, so the hubness prior is unchanged).
EXTRA_EXAMPLES = [{"id": "X01", "language": "en", "story": "I did my PhD in Hindi literature and taught Hindi at a degree college in Varanasi for 32 years. Grammar, spelling, translation and editing were my everyday work, and I have edited several school textbooks. Now I would like a few hours of work from home where my command of the language is still useful."}]
EXAMPLE_IDS = {"hi": ["P01", "P03"], "kn": ["P02"], "ta": ["P04"], "mr": ["P05"], "bn": ["P06"]}
EVAL_DIR = Path(__file__).resolve().parents[2] / "evaluation"


@app.get("/api/examples")
def api_examples(lang: str = "en"):
    """Example stories (from the synthetic profiles) in the chosen UI language, for tap-to-fill."""
    x = ix()
    pid = {p["id"]: p for p in x.profiles}
    picked = [pid[i] for i in EXAMPLE_IDS.get(lang, []) if i in pid]
    picked += [p for p in x.profiles if p["language"] == lang and p not in picked]
    if lang == "en":
        return EXTRA_EXAMPLES + [{"id": p["id"], "language": p["language"], "story": p["story"]}
                                 for p in [p for p in x.profiles if p["language"] == "en"][:1] + [pid["P01"]]]
    if len(picked) < 3:
        picked += [p for p in (pid.get("P01"), pid.get("P02"), pid.get("P04")) if p and p not in picked]
    return [{"id": p["id"], "language": p["language"], "story": p["story"]} for p in picked[:3]]


@app.get("/api/eval-summary")
def api_eval_summary():
    f = EVAL_DIR / "summary.json"
    if not f.exists():
        raise HTTPException(404)
    import json
    return json.loads(f.read_text())


@app.get("/eval/retrieval_chart.png")
def eval_chart():
    return FileResponse(EVAL_DIR / "charts" / "recall.png")


@app.get("/")
def root():
    landing = FRONT / "landing.html"
    return FileResponse(landing if landing.exists() else FRONT / "index.html")


@app.get("/app")
def app_page():
    return FileResponse(FRONT / "index.html")


app.mount("/", StaticFiles(directory=FRONT), name="static")
