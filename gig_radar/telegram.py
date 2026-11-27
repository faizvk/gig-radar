"""Send the daily list to Telegram. One message per gig so each proposal is
easy to copy on a phone."""

import json
import os
import time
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
        urllib.request.urlopen(req, timeout=30).read()
        time.sleep(1)


def chat_ids():
    """Helper for setup: list chats that have messaged the bot."""
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    data = json.loads(urllib.request.urlopen(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30).read())
    return sorted({(u["message"]["chat"]["id"], u["message"]["chat"].get("first_name", ""))
                   for u in data.get("result", []) if "message" in u})
