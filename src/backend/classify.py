"""Senior-fit tags, scam shield and age-bias flag.

Zero-shot prototype classification with Param 2 embeddings
(score = max sim to positive prototypes - max sim to negative prototypes)
plus a few classical regex signals. No other model is used.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
THRESH_PATH = DATA / "thresholds.json"

TAGS = ["part_time", "flexible_hours", "work_from_home", "seated", "low_physical", "no_smartphone"]
FLAGS = ["scam", "age_biased"]
CLASSES = TAGS + FLAGS

DEFAULT_THRESH = {c: {"method": "job_doc", "threshold": 0.0} for c in CLASSES}


def load_thresholds() -> dict:
    t = dict(DEFAULT_THRESH)
    if THRESH_PATH.exists():
        t.update(json.loads(THRESH_PATH.read_text()))
    return t


# ---------- regex signals (classical, multilingual keyword lists) ----------
MONEY = r"(₹|rs\.?|inr|रु|रुपये|ರೂ|ரூ|টাকা|రూ)"
SCAM_PATTERNS = [
    (r"(registration|joining|processing|security)\s*(fee|charge|deposit|amount)", "asks for a registration/joining fee"),
    (r"(पंजीकरण|रजिस्ट्रेशन|नोंदणी|ನೋಂದಣಿ|பதிவு|রেজিস্ট্রেশন|నమోదు|રજીસ્ટ્રેશન|രജിസ്ട്രേഷൻ)\s*\S{0,12}\s*(शुल्क|फीस|फी|ಶುಲ್ಕ|கட்டணம்|ফি|రుసుము|ફી|ഫീസ്)", "asks for a registration fee"),
    (r"(refundable\s+deposit|advance\s+payment|pay\s+(an?\s+)?advance)", "asks for a deposit or advance payment"),
    (r"(buy|purchase)\s+(our\s+|a\s+)?\S*\s*(starter\s+)?kit", "asks you to buy a kit"),
    (r"(किट|ಕಿಟ್|கிட்|কিট|కిట్)", "asks you to buy a kit"),
    (r"\botp\b|ओटीपी|ಒಟಿಪಿ", "asks for your OTP"),
    (r"(bank|atm)\s*(details|pin|password)|बैंक\s*(डिटेल|विवरण)|ಬ್ಯಾಂಕ್\s*ವಿವರ", "asks for bank details"),
    (r"(like|subscribe)\s+(youtube|videos?)|यूट्यूब|youtube\s*वीडियो", "pays for liking videos"),
    (r"telegram|टेलीग्राम|ಟೆಲಿಗ್ರಾಮ್|டெலிகிராம்|টেলিগ্রাম|టెలిగ్రామ్", "contact only through Telegram"),
    (r"(guaranteed|assured)\s+(income|earning|returns)|गारंटीड\s*कमाई|पक्की\s*कमाई", "promises guaranteed income"),
]

AGE_PATTERNS = [
    r"(below|under|upto|up\s+to|less\s+than|not\s+more\s+than|max(?:imum)?(?:\s+age)?(?:\s+limit)?)\s*:?\s*(\d{2})\s*(years|yrs|year)",
    r"age\s*(?:limit)?\s*:?\s*\d{2}\s*(?:-|–|to)\s*(\d{2})",
    r"\d{2}\s*(?:-|–|से|ते|to)\s*(\d{2})\s*(?:वर्ष|साल|years|yrs|ವರ್ಷ|வயது|বছর|సంవత్సర|વર્ષ|വയസ്സ്)",
    r"(\d{2})\s*(?:वर्ष|साल|वर्षांपेक्षा|ವರ್ಷ|வயது|বছর)\s*(?:से\s*कम|तक|पेक्षा\s*कमी|ಕ್ಕಿಂತ\s*ಕಡಿಮೆ|க்கு\s*கீழ்|এর\s*কম)",
    r"(?:अधिकतम\s*आयु|अधिकतम\s*उम्र|कमाल\s*वय|ಗರಿಷ್ಠ\s*ವಯಸ್ಸು|அதிகபட்ச\s*வயது|সর্বোচ্চ\s*বয়স)\s*:?\s*(\d{2})",
    r"(candidates?|applicants?|people|persons?|staff|aged?)\s+(?:of\s+age\s+)?(?:below|under|upto|up\s+to|less\s+than)\s+(\d{2})\b",
    r"\b(?:below|under)\s+(\d{2})\s+only\b",
    r"\b(young(\s+and)?\s+(dynamic|energetic)|freshers?\s+only|only\s+freshers?|young\s+(candidates?|people|boys|girls|freshers?|applicants?)|energetic\s+(candidates?|youth|boys|girls))\b",
    r"(युवा\s*(और|एवं)?\s*ऊर्जावान|केवल\s*फ्रेशर्स|ತರುಣ|இளைஞர்கள்\s*மட்டும்|তরুণ)",
]


NEGATION_BEFORE = re.compile(r"(\bno\b|\bnot\b|\bwithout\b|\bzero\b|\bnever\b|\bfree\b|कोई|बिना|नहीं|कोणतेही|ಯಾವುದೇ|எந்த|কোনো|ఎలాంటి|કોઈ)[^.।\n]{0,25}$")
NEGATION_AFTER = re.compile(r"^[^.।\n]{0,25}(नहीं|नाही|ಇಲ್ಲ|இல்லை|নেই|లేదు|નથી|ഇല്ല|\bnot\b|\bnil\b)")


def regex_scam(text: str) -> list[str]:
    """Classical keyword signals. A match is ignored when it is negated nearby ("no registration fee")."""
    t = text.lower()
    hits = []
    for pat, why in SCAM_PATTERNS:
        for m in re.finditer(pat, t, re.I):
            if NEGATION_BEFORE.search(t[max(0, m.start() - 30):m.start()]) or NEGATION_AFTER.search(t[m.end():m.end() + 30]):
                continue
            if why not in hits:
                hits.append(why)
            break
    return hits


def regex_age(text: str) -> str | None:
    """Return the offending phrase if the text sets a young upper age limit."""
    for pat in AGE_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            nums = [int(g) for g in m.groups() if g and g.isdigit()]
            if nums and max(nums) > 50:
                continue  # an upper limit above 50 is not targeting youth
            return m.group(0)
    return None


# ---------- prototype classifier ----------
METHODS = ["job_doc", "job_query", "unit_pos", "unit_pos_minus_unit_neg", "unit_pos_minus_job_neg"]


class PrototypeClassifier:
    """score = similarity to positive prototypes - similarity to negative prototypes.

    Variants: the whole job as one vector (as document, or as query with the classify instruction),
    or each sentence of the job separately ("units"; a scam or age limit usually sits in one line).
    The variant per class is chosen on the labelled jobs (evaluation/tuning/run_tuning.py --tune).
    """

    def __init__(self, protos: dict, embedder):
        self.protos = protos
        self.vecs = {}
        for c in CLASSES:
            p = protos[c]
            self.vecs[c] = (embedder.embed_docs(p["pos"]), embedder.embed_docs(p["neg"]))

    def scores(self, job_vecs, job_qvecs=None, unit_vecs=None, unit_owner=None) -> dict[str, dict[str, np.ndarray]]:
        out = {}
        n = len(job_vecs)
        for c, (pos, neg) in self.vecs.items():
            v = {"job_doc": (job_vecs @ pos.T).max(1) - (job_vecs @ neg.T).max(1)}
            if job_qvecs is not None:
                v["job_query"] = (job_qvecs @ pos.T).max(1) - (job_qvecs @ neg.T).max(1)
            if unit_vecs is not None:
                P = (unit_vecs @ pos.T).max(1); N = (unit_vecs @ neg.T).max(1)
                up = np.full(n, -9.0); un = np.full(n, -9.0)
                np.maximum.at(up, unit_owner, P); np.maximum.at(un, unit_owner, N)
                v["unit_pos"] = up
                v["unit_pos_minus_unit_neg"] = up - un
                v["unit_pos_minus_job_neg"] = up - (job_vecs @ neg.T).max(1)
            out[c] = v
        return out


def label_for(c: str, protos: dict) -> str:
    return protos.get(c, {}).get("label_en", c)
