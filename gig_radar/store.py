"""Remembers which gigs were already shown, so each one arrives only once.
The file is committed back to the repo by the daily workflow."""

import json
import os
import time

PATH = os.path.join(os.path.dirname(__file__), "..", "state", "seen.json")
KEEP_DAYS = 30


def load():
    try:
        with open(PATH) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(seen):
    cutoff = time.time() - KEEP_DAYS * 86400
    seen = {k: v for k, v in seen.items() if v >= cutoff}
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH, "w") as f:
        json.dump(seen, f, indent=0, sort_keys=True)
