"""Saves each SMS, then sends it. messages.py decides what to write and to whom."""

import threading
import unicodedata
from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from school.enrol import clean_phone

from .models import SmsMessage
from .provider import COMPANIES, SmsProblem, in_sandbox, send


def mode():
    """practice: only saved here. sandbox: shown on a pretend phone on the company's website.

    test: all go to one real phone. live: go to the parents.
    blocked: real sending is chosen, but nobody has said to which phones. Nothing is sent.
    """
    if settings.SMS_SERVICE not in COMPANIES:
        return "practice"
    if in_sandbox():
        return "sandbox"
    if settings.SMS_TEST_NUMBER:
        # A mistyped number must never mean "send to everyone".
        return "test" if clean_phone(settings.SMS_TEST_NUMBER) else "blocked"
    return "live" if settings.SMS_LIVE else "blocked"


def plain(text):
    """Special letters such as ũ make an SMS cost more than double, so they become u."""
    text = text.replace("’", "'").replace("‘", "'").replace("–", "-").replace("—", "-")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(text.split())


def queue(kind, person, text, learner=None, about=None, secret=None):
    """Saves one message as waiting. "secret" is a text that must not be readable later."""
    phone = clean_phone(person.phone) if person else ""
    problem = "" if phone else (
        "This parent has no correct phone number." if person else "No parent is linked to this learner."
    )
    message = SmsMessage.objects.create(
        kind=kind, person=person, learner=learner, about=about, phone=phone,
        text=plain(text)[:480], problem=problem, status="failed" if problem else "waiting",
    )
    if secret:
        message.secret = plain(secret)  # only in memory, never saved
    return message


def start(messages):
    """Sends waiting messages. Real ones go in the background, so that nobody waits for them."""
    messages = [m for m in messages if m.status == "waiting"]
    if not messages:
        return
    texts = {m.pk: getattr(m, "secret", m.text) for m in messages}
    if mode() in ("practice", "blocked"):
        deliver(texts)
    else:
        transaction.on_commit(lambda: threading.Thread(target=in_background, args=(texts,)).start())


def in_background(texts):
    try:
        deliver(texts)
    finally:
        connection.close()  # this thread opened its own


def deliver(texts):
    """{message id: text to send}. Saves what happened to each one."""
    broken = ""
    for pk, text in texts.items():
        # Only one caller can win this update, so no message is sent twice.
        if not SmsMessage.objects.filter(pk=pk, status="waiting").update(status="sending"):
            continue
        message = SmsMessage.objects.select_related("person").get(pk=pk)
        try:
            if broken:
                raise SmsProblem(broken)
            result = hand_over(message, text)
        except SmsProblem as problem:
            result = {"status": "failed", "problem": str(problem)[:200]}
            if problem.stop:
                broken = str(problem)
        except Exception:
            result = {"status": "failed", "problem": "Something went wrong. It may not have been sent."}
        SmsMessage.objects.filter(pk=pk).update(**result)


def hand_over(message, text):
    now = mode()
    if now == "practice":
        print(f"[Practice SMS to {message.phone}] {text}", flush=True)
        return {"status": "practice"}
    if now == "blocked":
        raise SmsProblem(
            "Real sending is not set up. Put a correct SMS_TEST_NUMBER in backend/.env.", stop=True)
    phone = message.phone
    if now == "sandbox":
        # Free, and no real phone gets it. So it is not counted as a real SMS.
        phone = clean_phone(settings.SMS_TEST_NUMBER) or phone
        return {"sent_to": phone, "reference": send(phone, text), "status": "practice"}
    if now == "test":
        phone = clean_phone(settings.SMS_TEST_NUMBER)
        today = SmsMessage.objects.filter(
            status="sent", sent_to=phone, created_at__date=timezone.localdate()
        ).count()
        if today >= settings.SMS_TEST_LIMIT:
            raise SmsProblem(
                f"Test limit: {settings.SMS_TEST_LIMIT} real SMS a day. This saves your credit.", stop=True)
    elif message.person and message.person.username.startswith("demo_"):
        raise SmsProblem("Demo accounts never get real SMS.")  # their numbers may be a stranger's
    return {"sent_to": phone, "reference": send(phone, text), "status": "sent"}


def tidy():
    """Messages that were left behind, for example because Django was stopped."""
    old = SmsMessage.objects.filter(created_at__lt=timezone.now() - timedelta(minutes=30))
    old.filter(status="waiting").update(
        status="failed", problem="Django was stopped before this was sent.")
    old.filter(status="sending").update(
        status="failed", problem="Django was stopped while sending. It may have arrived.")


def retry(message):
    """Tries a failed message again. The parent's number may have been corrected since."""
    phone = clean_phone(message.person.phone)
    if not phone:
        raise SmsProblem("First correct this parent's phone number in Staff & Parents.")
    # A new time, so that tidy() leaves it alone.
    won = SmsMessage.objects.filter(pk=message.pk, status="failed").update(
        status="waiting", problem="", phone=phone, sent_to="", created_at=timezone.now())
    if won:
        message.refresh_from_db()
        start([message])
