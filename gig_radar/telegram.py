"""Send the daily list to Telegram. One message per gig so each proposal is
easy to copy on a phone."""

import json
import os
import time
import urllib.error
import urllib.request

LIMIT = 4000  # Telegram caps messages at 4096 characters


def enabled():
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def send(text):
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    for i in range(0, len(text), LIMIT):
        body = json.dumps({
            "chat_id": chat, "text": text[i:i + LIMIT], "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=body,
                                     headers={"Content-Type": "application/json"})
        _post(req)
        time.sleep(1)


def _post(req, tries=4):
    """Retry network blips and Telegram's rate limit (429 retry_after)."""
    for attempt in range(tries):
        try:
            return urllib.request.urlopen(req, timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < tries - 1:
                try:
                    wait = json.loads(e.read()).get("parameters", {}).get("retry_after", 5)
                except Exception:
                    wait = 5
                time.sleep(wait + 1)
                continue
            raise
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt < tries - 1:
                time.sleep(3 * (attempt + 1))
                continue
            raise


def chat_ids():
    """Helper for setup: list chats that have messaged the bot."""
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    data = json.loads(urllib.request.urlopen(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30).read())
    return sorted({(u["message"]["chat"]["id"], u["message"]["chat"].get("first_name", ""))
                   for u in data.get("result", []) if "message" in u})
