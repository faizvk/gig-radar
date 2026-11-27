"""Collectors for gig sources that allow automated reads.

Each collector returns a list of Gig dicts with the same keys, so the rest of
the pipeline never cares where a gig came from. A collector that fails logs a
warning and returns [] so one broken source never stops the daily run.
"""

import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = "gig-radar/0.1 (+https://github.com/faizvk/gig-radar)"


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_json(url):
    return json.loads(fetch(url))


def strip_html(text):
    text = re.sub(r"<(br|p|li|div|h\d)[^>]*>", "\n", text or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def gig(source, id_, title, url, description, posted_ts, budget="", kind="", extra=None):
    return {
        "key": f"{source}:{id_}",
        "source": source,
        "title": (title or "").strip(),
        "url": url,
        "description": strip_html(description)[:4000],
        "posted_ts": int(posted_ts or time.time()),
        "budget": budget,
        "kind": kind,
        "extra": extra or {},
    }


def iso_ts(value):
    try:
        return int(time.mktime(time.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")))
    except Exception:
        return int(time.time())


# --- Freelancer.com (public projects API) -----------------------------------

FREELANCER_QUERIES = ["next.js", "react", "chatbot", "ai agent", "fastapi", "mcp", "node.js", "api integration"]


def freelancer(profile):
    out, seen = [], set()
    for q in FREELANCER_QUERIES:
        params = urllib.parse.urlencode({
            "query": q, "limit": 30, "full_description": "true", "job_details": "true",
            "sort_field": "time_updated",
        })
        data = fetch_json(f"https://www.freelancer.com/api/projects/0.1/projects/active/?{params}")
        for p in data["result"]["projects"]:
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            b, cur = p.get("budget") or {}, (p.get("currency") or {}).get("code", "")
            rate = "/hr" if p.get("type") == "hourly" else ""
            budget = f"{cur} {b.get('minimum') or '?'}–{b.get('maximum') or '?'}{rate}"
            bids = (p.get("bid_stats") or {}).get("bid_count", 0)
            out.append(gig(
                "freelancer", p["id"], p["title"],
                f"https://www.freelancer.com/projects/{p['seo_url']}",
                p.get("description") or p.get("preview_description", ""),
                p.get("time_submitted"), budget, p.get("type", ""),
                {"bids": bids, "skills": [j["name"] for j in p.get("jobs", [])],
                 "currency": cur, "budget_min": b.get("minimum"), "budget_max": b.get("maximum")},
            ))
        time.sleep(1)
    return out


SOURCES = {
    "freelancer": freelancer,
}


def collect(profile, only=None):
    gigs, stats = [], {}
    for name, fn in SOURCES.items():
        if only and name not in only:
            continue
        try:
            found = fn(profile)
            stats[name] = len(found)
            gigs.extend(found)
        except Exception as e:  # one bad source must not stop the run
            stats[name] = f"error: {e.__class__.__name__}"
            print(f"[warn] source {name} failed: {e}", file=sys.stderr)
    return gigs, stats
