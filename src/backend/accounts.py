"""Simple accounts for Anubhav: name + phone number + 4-digit PIN (easy for older users, no email needed).

Optional by design: every feature works without an account (the demo must open in a private window).
An account remembers your story, preferences and saved jobs across devices, and lets employers publish jobs.
No AI here: PINs are hashed with PBKDF2, sessions are random tokens in an httpOnly cookie.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

DB_PATH = Path(os.getenv("APP_DB") or ("/tmp/app.sqlite" if os.getenv("VERCEL") else Path(__file__).resolve().parents[1] / "data" / "app.sqlite"))
COOKIE = "anubhav_session"
MAX_FAILS, FAIL_WINDOW = 5, 600  # 5 wrong PINs per phone per 10 minutes

_lock = threading.Lock()
_db = sqlite3.connect(DB_PATH, check_same_thread=False)
_db.row_factory = sqlite3.Row
_db.executescript("""
CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT, phone TEXT UNIQUE, pin_hash TEXT, salt TEXT,
                                  role TEXT, city TEXT, created REAL);
CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, user_id INTEGER, created REAL);
CREATE TABLE IF NOT EXISTS profiles (user_id INTEGER PRIMARY KEY, story TEXT, prefs TEXT, lang TEXT, updated REAL);
CREATE TABLE IF NOT EXISTS saved (user_id INTEGER, job_id TEXT, job TEXT, created REAL, PRIMARY KEY (user_id, job_id));
CREATE TABLE IF NOT EXISTS posted_jobs (id TEXT PRIMARY KEY, user_id INTEGER, job TEXT, created REAL);
CREATE TABLE IF NOT EXISTS fails (phone TEXT, t REAL);
""")
_db.commit()


class AuthError(Exception):
    pass


def norm_phone(phone: str) -> str:
    d = re.sub(r"\D", "", phone or "")
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    if len(d) == 11 and d.startswith("0"):
        d = d[1:]
    if len(d) != 10 or d[0] not in "6789":
        raise AuthError("Please enter a 10-digit Indian mobile number.")
    return d


def _hash(pin: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 200_000).hex()


def _check_pin(pin: str):
    if not re.fullmatch(r"\d{4}", pin or ""):
        raise AuthError("The PIN must be 4 digits.")


def _new_session(user_id: int) -> str:
    tok = secrets.token_urlsafe(32)
    _db.execute("INSERT INTO sessions VALUES (?,?,?)", (tok, user_id, time.time()))
    _db.commit()
    return tok


def register(name: str, phone: str, pin: str, role: str, city: str | None = None) -> tuple[dict, str]:
    name = (name or "").strip()[:80]
    if len(name) < 2:
        raise AuthError("Please tell us your name.")
    phone = norm_phone(phone); _check_pin(pin)
    role = "employer" if role == "employer" else "seeker"
    salt = secrets.token_hex(16)
    with _lock:
        if _db.execute("SELECT 1 FROM users WHERE phone=?", (phone,)).fetchone():
            raise AuthError("This number already has an account. Please sign in.")
        cur = _db.execute("INSERT INTO users (name, phone, pin_hash, salt, role, city, created) VALUES (?,?,?,?,?,?,?)",
                          (name, phone, _hash(pin, salt), salt, role, city, time.time()))
        _db.commit()
        return user(cur.lastrowid), _new_session(cur.lastrowid)


def login(phone: str, pin: str) -> tuple[dict, str]:
    phone = norm_phone(phone); _check_pin(pin)
    with _lock:
        now = time.time()
        _db.execute("DELETE FROM fails WHERE t < ?", (now - FAIL_WINDOW,))
        n = _db.execute("SELECT COUNT(*) FROM fails WHERE phone=?", (phone,)).fetchone()[0]
        if n >= MAX_FAILS:
            raise AuthError("Too many wrong PINs. Please wait 10 minutes and try again.")
        row = _db.execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()
        if not row or not secrets.compare_digest(row["pin_hash"], _hash(pin, row["salt"])):
            _db.execute("INSERT INTO fails VALUES (?,?)", (phone, now)); _db.commit()
            raise AuthError("That number and PIN do not match.")
        return user(row["id"]), _new_session(row["id"])


def logout(token: str | None):
    if token:
        with _lock:
            _db.execute("DELETE FROM sessions WHERE token=?", (token,)); _db.commit()


def user(uid: int) -> dict:
    r = _db.execute("SELECT id, name, phone, role, city FROM users WHERE id=?", (uid,)).fetchone()
    if not r:
        return {}
    d = dict(r)
    d["phone_masked"] = "•••••• " + d.pop("phone")[-4:]
    return d


def from_token(token: str | None) -> dict | None:
    if not token:
        return None
    r = _db.execute("SELECT user_id FROM sessions WHERE token=?", (token,)).fetchone()
    return user(r[0]) if r else None


def delete_account(uid: int):
    """Remove the user and everything stored for them. Their published jobs stay listed until restart, then go."""
    with _lock:
        for t in ("sessions", "profiles", "saved", "posted_jobs"):
            _db.execute(f"DELETE FROM {t} WHERE user_id=?", (uid,))
        _db.execute("DELETE FROM users WHERE id=?", (uid,))
        _db.commit()


# ---- profile + saved jobs ----
def get_profile(uid: int) -> dict:
    r = _db.execute("SELECT story, prefs, lang FROM profiles WHERE user_id=?", (uid,)).fetchone()
    return {"story": r["story"], "prefs": json.loads(r["prefs"] or "{}"), "lang": r["lang"]} if r else {"story": "", "prefs": {}, "lang": None}


def set_profile(uid: int, story: str, prefs: dict, lang: str | None):
    with _lock:
        _db.execute("INSERT OR REPLACE INTO profiles VALUES (?,?,?,?,?)", (uid, story[:5000], json.dumps(prefs), lang, time.time()))
        _db.commit()


def list_saved(uid: int) -> list[dict]:
    return [json.loads(r[0]) for r in _db.execute("SELECT job FROM saved WHERE user_id=? ORDER BY created DESC", (uid,))]


def save_job(uid: int, job: dict):
    with _lock:
        _db.execute("INSERT OR REPLACE INTO saved VALUES (?,?,?,?)", (uid, job["id"], json.dumps(job, ensure_ascii=False)[:20000], time.time()))
        _db.commit()


def unsave_job(uid: int, job_id: str):
    with _lock:
        _db.execute("DELETE FROM saved WHERE user_id=? AND job_id=?", (uid, job_id)); _db.commit()


# ---- jobs published by employers ----
def next_job_id() -> str:
    n = _db.execute("SELECT COUNT(*) FROM posted_jobs").fetchone()[0]
    return f"U{n + 1:04d}"


def add_posted(uid: int, job: dict):
    with _lock:
        _db.execute("INSERT INTO posted_jobs VALUES (?,?,?,?)", (job["id"], uid, json.dumps(job, ensure_ascii=False), time.time()))
        _db.commit()


def posted_jobs(uid: int | None = None) -> list[dict]:
    q = "SELECT job FROM posted_jobs" + (" WHERE user_id=?" if uid else "") + " ORDER BY created"
    return [json.loads(r[0]) for r in _db.execute(q, (uid,) if uid else ())]


SCRIPTS = [("hi", "ऀ", "ॿ"), ("bn", "ঀ", "৿"), ("gu", "઀", "૿"), ("ta", "஀", "௿"),
           ("te", "ఀ", "౿"), ("kn", "ಀ", "೿"), ("ml", "ഀ", "ൿ")]


def script_language(text: str) -> str:
    """Language badge from the Unicode script (a classical rule, not a model). Devanagari is shown as Hindi."""
    counts = {code: sum(lo <= ch <= hi for ch in text) for code, lo, hi in SCRIPTS}
    code, n = max(counts.items(), key=lambda kv: kv[1])
    return code if n > 5 else "en"
