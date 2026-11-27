"""Minimal Gemini client (REST, no SDK) that returns parsed JSON."""

import json
import os
import re
import socket
import time
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta/models"
GEMINI_URL = BASE + "/{model}:generateContent"
LIST_URL = BASE + "?pageSize=200"
TIMEOUT = 180  # seconds per request


def enabled():
    return bool(os.environ.get("GEMINI_API_KEY"))


_models = None


def _list_models():
    req = urllib.request.Request(LIST_URL, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read()).get("models", [])


def _version(name):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", name)] or [0.0]


def models():
    """Models to try, best first. GEMINI_MODEL (if set) goes first; then
    standard Flash models newest first, then Flash-Lite as a last resort.
    Model names get retired, so nothing is hard-coded."""
    global _models
    if _models is not None:
        return _models
    names = [m["name"].split("/", 1)[-1] for m in _list_models()
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    skip = ("image", "tts", "audio", "live", "embedding", "thinking", "exp", "preview", "8b")
    usable = [n for n in names if "flash" in n and not any(x in n for x in skip)]
    usable.sort(key=lambda n: ("lite" in n, [-v for v in _version(n)], "latest" in n))
    pinned = os.environ.get("GEMINI_MODEL")
    _models = ([pinned] if pinned else []) + [n for n in usable if n != pinned]
    if not _models:
        raise RuntimeError("No Gemini Flash model available for this API key")
    print(f"[info] Gemini models to try: {', '.join(_models[:4])}")
    return _models


def pick_model():
    return models()[0]


def _call(model, body):
    req = urllib.request.Request(
        GEMINI_URL.format(model=model),
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        data = json.loads(r.read())
    return json.loads(data["candidates"][0]["content"]["parts"][0]["text"])


def ask_json(system, prompt, temperature=0.4, retries=2):
    """Try each model in turn; on overload/rate-limit/not-found, retry with
    backoff and then fall through to the next model. A model that works is
    moved to the front for the rest of the run."""
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    last = None
    for model in list(models()):
        for attempt in range(retries):
            try:
                out = _call(model, body)
                if _models[0] != model:
                    _models.remove(model)
                    _models.insert(0, model)
                    print(f"[info] switched to Gemini model {model}")
                return out
            except urllib.error.HTTPError as e:
                last = e
                if e.code == 404:
                    break  # model retired: next model
                if e.code in (429, 500, 503) and attempt < retries - 1:
                    time.sleep(15 * (attempt + 1))
                    continue
                if e.code in (429, 500, 503):
                    break  # still busy: next model
                raise
            except (TimeoutError, socket.timeout, urllib.error.URLError, ConnectionError) as e:
                last = e
                if attempt < retries - 1:
                    time.sleep(5)
                    continue
                break  # slow or unreachable: next model
            except (KeyError, IndexError, json.JSONDecodeError) as e:
                last = e
                time.sleep(3)
    raise last or RuntimeError("Gemini call failed")
