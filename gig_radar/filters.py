"""Cheap rule-based filtering before any AI call, so the AI only sees gigs
that could plausibly fit."""

import re
import time

# Rough rates, only used to compare budgets against the minimum.
TO_USD = {"USD": 1, "INR": 1 / 88, "EUR": 1.08, "GBP": 1.27, "CAD": 0.72, "AUD": 0.65,
          "NZD": 0.6, "SGD": 0.75, "HKD": 0.13, "AED": 0.27, "PHP": 0.017, "PKR": 0.0036}

SCAM_PATTERNS = [
    r"\btelegram\b.*\b(contact|message|dm)\b", r"\bwhatsapp\b.*\b(contact|message)\b",
    r"\bpay (a )?(fee|deposit)\b", r"\bsend (your )?(id|passport|bank)\b",
    r"\bunpaid (test|trial)\b", r"\bcrypto (payment|wallet)\b.*\bupfront\b",
]


def skill_hits(gig, profile):
    blob = f"{gig['title']} {gig['description']} {' '.join(gig['extra'].get('skills', []))}".lower()
    return sorted({s for s in profile["skills"] if re.search(rf"(?<![a-z]){re.escape(s)}(?![a-z])", blob)})


def scam_flags(gig):
    blob = f"{gig['title']} {gig['description']}".lower()
    return [p for p in SCAM_PATTERNS if re.search(p, blob)]


def budget_usd(gig):
    ex = gig["extra"]
    hi = ex.get("budget_max") or ex.get("budget_min")
    rate = TO_USD.get(ex.get("currency", ""))
    if hi and rate:
        return hi * rate
    return None


def prefilter(gigs, profile, seen):
    now = time.time()
    max_age = profile["max_age_hours"] * 3600
    # Monthly HN threads: posts stay open for weeks.
    long_lived = {"hn": 30 * 86400}
    kept, dropped = [], {}

    def drop(reason):
        dropped[reason] = dropped.get(reason, 0) + 1

    for g in gigs:
        blob = f"{g['title']} {g['description']}".lower()
        if g["key"] in seen:
            drop("already seen")
        elif now - g["posted_ts"] > long_lived.get(g["source"], max_age):
            drop("too old")
        elif any(a in blob for a in profile["avoid"]):
            drop("avoid list")
        elif g["source"] == "freelancer" and g["extra"].get("bids", 0) > profile["max_freelancer_bids"]:
            drop("too many bids")
        elif (b := budget_usd(g)) is not None and b < profile["min_budget_usd"]:
            drop("budget too low")
        else:
            hits = skill_hits(g, profile)
            if len(hits) < 1:
                drop("no skill match")
                continue
            g["skill_hits"] = hits
            g["scam_flags"] = scam_flags(g)
            kept.append(g)
    # Most skill overlap first, newest first within that.
    kept.sort(key=lambda g: (-len(g["skill_hits"]), -g["posted_ts"]))
    return kept, dropped
