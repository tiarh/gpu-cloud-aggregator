"""Telegram alert helper."""
import requests


def send_telegram(msg: str, bot_token: str = None, chat_id: str = None):
    if not bot_token or not chat_id:
        return False
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": msg, "parse_mode": "HTML"}
    try:
        r = requests.post(url, json=payload, timeout=10)
        return r.json().get("ok", False)
    except Exception:
        return False


def send_alert(title: str, body: str, bot_token: str = None, chat_id: str = None):
    msg = f"🚨 <b>{title}</b>\n\n{body}"
    return send_telegram(msg, bot_token, chat_id)