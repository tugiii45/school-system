"""Talks to Mobile Sasa, the company that sends the SMS. Nothing else in the project does.

To use another company, change only this file.
"""

import requests
from django.conf import settings

ADDRESS = "https://api.mobilesasa.com/v1/send/message"

# Their codes: https://docs.mobilesasa.com/responses
STOP = {  # the next message would fail in the same way
    "0401": "Mobile Sasa refused the token. Check MOBILESASA_TOKEN in backend/.env.",
    "0402": "There is no SMS credit left. Top up on Mobile Sasa.",
    "0403": "The token may not send messages. Make a new one that can.",
    "0404": "Mobile Sasa does not know the sender name. Check MOBILESASA_SENDER in backend/.env.",
}


class SmsProblem(Exception):
    """The message is for the administrator. "stop" means: don't try the rest either."""

    def __init__(self, message, stop=False):
        super().__init__(message)
        self.stop = stop


def send(phone, text):
    """Hands over one message, and returns the company's id for it."""
    if not settings.MOBILESASA_TOKEN:
        raise SmsProblem("MOBILESASA_TOKEN is missing in backend/.env.", stop=True)
    try:
        res = requests.post(
            ADDRESS,
            json={"senderID": settings.MOBILESASA_SENDER, "phone": phone, "message": text},
            headers={"Authorization": f"Bearer {settings.MOBILESASA_TOKEN}"},
            timeout=20,
        )
    except requests.ConnectionError:
        raise SmsProblem("Could not reach Mobile Sasa. Check the internet connection.", stop=True)
    except requests.RequestException:
        raise SmsProblem("Mobile Sasa did not answer in time. This SMS may still have been sent.")
    try:
        data = res.json()
    except ValueError:
        data = None
    if not isinstance(data, dict):
        data = {}
    if res.ok and data.get("status") is True:
        return str(data.get("messageId") or "")[:60]

    code = str(data.get("responseCode") or f"0{res.status_code}")
    if code in STOP:
        raise SmsProblem(STOP[code], stop=True)
    if code == "0409":
        raise SmsProblem("This phone already got the same message today.")
    reason = data.get("message")
    raise SmsProblem(f"Mobile Sasa said: {reason if isinstance(reason, str) and reason else code}")
