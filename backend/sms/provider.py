"""Talks to the company that sends the SMS. Nothing else in the project does.

SMS_SERVICE in backend/.env chooses the company. To add another one, write a function
like the two below and put it in COMPANIES.
"""

import requests
from django.conf import settings


class SmsProblem(Exception):
    """The message is for the administrator. "stop" means: don't try the rest either."""

    def __init__(self, message, stop=False):
        super().__init__(message)
        self.stop = stop


def ask(company, address, **request):
    """Sends the request. Returns the answer, and its data as a dictionary."""
    try:
        res = requests.post(address, timeout=20, **request)
    except requests.ConnectionError:
        raise SmsProblem(f"Could not reach {company}. Check the internet connection.", stop=True)
    except requests.RequestException:
        raise SmsProblem(f"{company} did not answer in time. This SMS may still have been sent.")
    try:
        data = res.json()
    except ValueError:
        data = None
    return res, data if isinstance(data, dict) else {}


# --- Mobile Sasa. Their codes: https://docs.mobilesasa.com/responses

SASA_STOP = {  # the next message would fail in the same way
    "0401": "Mobile Sasa refused the token. Check MOBILESASA_TOKEN in backend/.env.",
    "0402": "There is no SMS credit left. Top up on Mobile Sasa.",
    "0403": "The token may not send messages. Make a new one that can.",
    "0404": "Mobile Sasa does not know the sender name. Check MOBILESASA_SENDER in backend/.env.",
}


def mobile_sasa(phone, text):
    if not settings.MOBILESASA_TOKEN:
        raise SmsProblem("MOBILESASA_TOKEN is missing in backend/.env.", stop=True)
    res, data = ask(
        "Mobile Sasa", "https://api.mobilesasa.com/v1/send/message",
        json={"senderID": settings.MOBILESASA_SENDER, "phone": phone, "message": text},
        headers={"Authorization": f"Bearer {settings.MOBILESASA_TOKEN}"},
    )
    if res.ok and data.get("status") is True:
        return data.get("messageId")

    code = str(data.get("responseCode") or f"0{res.status_code}")
    if code in SASA_STOP:
        raise SmsProblem(SASA_STOP[code], stop=True)
    if code == "0409":
        raise SmsProblem("This phone already got the same message today.")
    reason = data.get("message")
    raise SmsProblem(f"Mobile Sasa said: {reason if isinstance(reason, str) and reason else code}")


# --- Africa's Talking

AT_STOP = {
    "InvalidSenderId": "Africa's Talking does not know the sender name. Check AT_SENDER in backend/.env.",
    "InsufficientBalance": "There is no SMS credit left. Top up on Africa's Talking.",
}


def in_sandbox():
    """The sandbox only shows messages on a pretend phone on their website."""
    return settings.SMS_SERVICE == "africastalking" and settings.AT_USERNAME.lower() == "sandbox"


def africas_talking(phone, text):
    if not settings.AT_API_KEY:
        raise SmsProblem("AT_API_KEY is missing in backend/.env.", stop=True)
    sandbox = in_sandbox()
    form = {
        "username": "sandbox" if sandbox else settings.AT_USERNAME,
        "to": f"+254{phone[1:]}",  # 0712... becomes +254712...
        "message": text,
    }
    if settings.AT_SENDER:
        form["from"] = settings.AT_SENDER
    res, data = ask(
        "Africa's Talking",
        f"https://api.{'sandbox.' if sandbox else ''}africastalking.com/version1/messaging",
        data=form, headers={"apiKey": settings.AT_API_KEY, "Accept": "application/json"},
    )
    if res.status_code == 401:
        raise SmsProblem(
            "Africa's Talking refused the key. Check AT_API_KEY and AT_USERNAME in backend/.env. "
            "A new key can need a few minutes.", stop=True)

    answer = data.get("SMSMessageData")
    answer = answer if isinstance(answer, dict) else {}
    people = answer.get("Recipients")
    person = people[0] if isinstance(people, list) and people and isinstance(people[0], dict) else {}
    if res.ok and person.get("statusCode") in (100, 101, 102):  # processed, sent, queued
        return person.get("messageId")

    # Without a recipient, the reason is in the general message.
    reason = person.get("status") or answer.get("Message")
    reason = reason if isinstance(reason, str) and reason else f"error {res.status_code}"
    if reason in AT_STOP:
        raise SmsProblem(AT_STOP[reason], stop=True)
    raise SmsProblem(f"Africa's Talking said: {reason}")


COMPANIES = {
    "mobilesasa": ("Mobile Sasa", mobile_sasa),
    "africastalking": ("Africa's Talking", africas_talking),
}


def company():
    return COMPANIES[settings.SMS_SERVICE][0]


def send(phone, text):
    """Hands over one message, and returns the company's id for it."""
    return str(COMPANIES[settings.SMS_SERVICE][1](phone, text) or "")[:60]
