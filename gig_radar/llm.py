"""Minimal Gemini client (REST, no SDK) that returns parsed JSON."""

import json
import os
import re
import time
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_URL = BASE + "/{model}:generateContent"
LIST_URL = BASE + "?pageSize=200"


def enabled():
    return bool(os.environ.get("GEMINI_API_KEY"))


_model = None


def _list_models():
    req = urllib.request.Request(LIST_URL, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read()).get("models", [])


def pick_model():
    """Use GEMINI_MODEL if set, else the newest Flash text model the key can use.
    Model names get retired, so this avoids hard-coding one."""
    global _model
    if _model:
        return _model
    if os.environ.get("GEMINI_MODEL"):
        _model = os.environ["GEMINI_MODEL"]
        return _model
    names = [m["name"].split("/", 1)[-1] for m in _list_models()
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    skip = ("lite", "image", "tts", "audio", "live", "embedding", "thinking", "exp", "preview", "8b")
    flash = [n for n in names if "flash" in n and not any(x in n for x in skip)]
    candidates = flash or [n for n in names if "flash" in n] or names
    if not candidates:
        raise RuntimeError("No Gemini model available for this API key")

    def version(n):
        nums = re.findall(r"\d+(?:\.\d+)?", n)
        return [float(x) for x in nums] or [0.0]

    _model = max(candidates, key=lambda n: (version(n), "latest" not in n))
    print(f"[info] using Gemini model {_model}")
    return _model


def ask_json(system, prompt, temperature=0.4, retries=3):
    model = pick_model()
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read())
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except urllib.error.HTTPError as e:
            # 429 = free-tier rate limit; back off and retry.
            if e.code in (429, 500, 503) and attempt < retries - 1:
                time.sleep(20 * (attempt + 1))
                continue
            raise
        except (KeyError, IndexError, json.JSONDecodeError):
            if attempt < retries - 1:
                time.sleep(3)
                continue
            raise
