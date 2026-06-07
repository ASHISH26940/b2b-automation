import requests
from src.config import Config

BASE_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT = 30


def send_email(to_email: str, to_name: str, subject: str, html_body: str) -> str:
    if not Config.BREVO_API_KEY:
        raise RuntimeError("BREVO_API_KEY not set in .env")
    if not Config.BREVO_SENDER_EMAIL:
        raise RuntimeError("BREVO_SENDER_EMAIL not set in .env")

    headers = {
        "api-key": Config.BREVO_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {
        "sender": {
            "name": Config.BREVO_SENDER_NAME,
            "email": Config.BREVO_SENDER_EMAIL,
        },
        "to": [{"email": to_email, "name": to_name}],
        "subject": subject,
        "htmlContent": html_body,
    }

    resp = requests.post(BASE_URL, headers=headers, json=payload, timeout=TIMEOUT)

    if resp.status_code == 429:
        raise RuntimeError("Brevo rate limited")
    if resp.status_code == 401:
        raise RuntimeError("Brevo auth failed — check BREVO_API_KEY")
    if resp.status_code != 201:
        raise RuntimeError(f"Brevo error {resp.status_code}: {resp.text}")

    message_id = resp.json().get("messageId", "")
    print(f"  [Brevo] sent to {to_email} — {message_id}")
    return message_id
