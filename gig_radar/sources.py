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


# --- Hacker News: monthly hiring threads ------------------------------------
# "Who is hiring" posts tagged CONTRACT / FREELANCE / PART-TIME, plus any
# "SEEKING FREELANCER" posts in the freelancer thread. Posts stay valid all
# month, so filters.py gives this source a longer age limit.

HN_THREADS = ['"Ask HN: Who is hiring?"', '"Freelancer? Seeking freelancer?"']
HN_CONTRACT = re.compile(r"\b(contract|contractor|freelance|part[- ]time)\b", re.I)


def hn(profile):
    out = []
    for title in HN_THREADS:
        q = urllib.parse.quote(title)
        hits = fetch_json(f"https://hn.algolia.com/api/v1/search_by_date?query={q}&tags=story,author_whoishiring&hitsPerPage=1")["hits"]
        if not hits:
            continue
        thread = fetch_json(f"https://hn.algolia.com/api/v1/items/{hits[0]['objectID']}")
        for c in thread.get("children", []):
            text = strip_html(c.get("text") or "")
            first = text.split("\n", 1)[0][:160]
            hiring_freelancer = text.upper().startswith("SEEKING FREELANCER")
            contract_role = "Who is hiring" in title and HN_CONTRACT.search(first)
            if not (hiring_freelancer or contract_role):
                continue
            out.append(gig("hn", c["id"], first, f"https://news.ycombinator.com/item?id={c['id']}",
                           text, c.get("created_at_i"), kind="contract",
                           extra={"author": c.get("author")}))
    return out


# --- Remote job boards: keep only contract / freelance roles ----------------

def remotive(profile):
    jobs = fetch_json("https://remotive.com/api/remote-jobs?category=software-dev&limit=200")["jobs"]
    return [gig("remotive", j["id"], f"{j['title']} — {j['company_name']}", j["url"], j["description"],
                iso_ts(j["publication_date"]), j.get("salary", ""), j["job_type"],
                {"location": j.get("candidate_required_location")})
            for j in jobs if j["job_type"] in ("contract", "freelance")]


def jobicy(profile):
    jobs = fetch_json("https://jobicy.com/api/v2/remote-jobs?count=100&industry=engineering")["jobs"]
    out = []
    for j in jobs:
        kinds = " ".join(j.get("jobType") or []).lower()
        if "contract" in kinds or "freelance" in kinds:
            out.append(gig("jobicy", j["id"], f"{j['jobTitle']} — {j['companyName']}", j["url"],
                           j.get("jobDescription") or j.get("jobExcerpt"), iso_ts(j.get("pubDate", "")),
                           kind=kinds, extra={"location": j.get("jobGeo")}))
    return out


def remoteok(profile):
    jobs = fetch_json("https://remoteok.com/api")[1:]
    out = []
    for j in jobs:
        tags = [t.lower() for t in j.get("tags") or []]
        blob = (j.get("position", "") + " " + " ".join(tags)).lower()
        if not any(k in blob for k in ("contract", "freelance")):
            continue
        sal = f"USD {j['salary_min']}–{j['salary_max']}/yr" if j.get("salary_max") else ""
        out.append(gig("remoteok", j["id"], f"{j['position']} — {j['company']}", j["url"], j.get("description"),
                       j.get("epoch"), sal, "contract", {"location": j.get("location"), "tags": tags}))
    return out


def himalayas(profile):
    out = []
    for offset in (0, 20, 40):
        data = fetch_json(f"https://himalayas.app/jobs/api?limit=20&offset={offset}")
        for j in data["jobs"]:
            if (j.get("employmentType") or "").lower() not in ("contractor", "contract", "freelance", "temporary"):
                continue
            sal = f"{j.get('currency') or 'USD'} {j['minSalary']}–{j['maxSalary']}" if j.get("maxSalary") else ""
            out.append(gig("himalayas", j["guid"], f"{j['title']} — {j['companyName']}", j["applicationLink"],
                           j.get("description") or j.get("excerpt"), j.get("pubDate"), sal,
                           j.get("employmentType"), {"location": j.get("locationRestrictions")}))
        time.sleep(1)
    return out


WWR_FEEDS = [
    "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-front-end-programming-jobs.rss",
]


def wwr(profile):
    out = []
    for feed in WWR_FEEDS:
        root = ET.fromstring(fetch(feed))
        for item in root.iter("item"):
            kind = (item.findtext("type") or "").lower()
            if "contract" not in kind and "freelance" not in kind:
                continue
            link = item.findtext("link") or ""
            ts = time.mktime(time.strptime(item.findtext("pubDate")[:25], "%a, %d %b %Y %H:%M:%S"))
            out.append(gig("wwr", link.rsplit("/", 1)[-1], item.findtext("title"), link,
                           item.findtext("description"), ts, kind=kind))
    return out


SOURCES = {
    "freelancer": freelancer,
    "hn": hn,
    "remotive": remotive,
    "jobicy": jobicy,
    "remoteok": remoteok,
    "himalayas": himalayas,
    "wwr": wwr,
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
