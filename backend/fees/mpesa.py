"""Talks to Safaricom's Daraja service. Nothing else in the project does."""

import base64
import re

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

WAITING_CODES = {"4999", "500.001.1001"}  # Safaricom is still working on it


class MpesaError(Exception):
    """The message is safe to show to a parent."""


def is_ready():
    return all((
        settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET,
        settings.MPESA_SHORTCODE, settings.MPESA_PASSKEY,
    ))


def is_test():
    return settings.MPESA_ENV != "production"


def base_url():
    return "https://sandbox.safaricom.co.ke" if is_test() else "https://api.safaricom.co.ke"


def clean_phone(phone):
    """0712 345 678, +254712345678 and 712345678 all become 254712345678."""
    digits = re.sub(r"[\s\-()+]", "", phone)
    match = re.fullmatch(r"(?:254|0)?([17][0-9]{8})", digits)
    if not match:
        raise MpesaError("Enter a Safaricom number, such as 0712 345 678.")
    return "254" + match[1]


def get_token(fresh=False):
    token = None if fresh else cache.get("mpesa-token")
    if token:
        return token
    try:
        res = requests.get(
            f"{base_url()}/oauth/v1/generate?grant_type=client_credentials",
            auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET),
            timeout=20,
        )
        token = res.json()["access_token"]
    except (requests.RequestException, ValueError, KeyError):
        raise MpesaError(
            "Could not log in to M-Pesa. Check the consumer key and secret in the .env file."
        )
    cache.set("mpesa-token", token, 50 * 60)  # Safaricom's tokens last an hour
    return token


def post(path, body):
    """Returns Safaricom's answer. Tries once more if the token had expired."""
    for fresh in (False, True):
        try:
            res = requests.post(
                f"{base_url()}{path}", json=body, timeout=30,
                headers={"Authorization": f"Bearer {get_token(fresh)}"},
            )
            data = res.json()
        except (requests.RequestException, ValueError):
            raise MpesaError("M-Pesa is not answering right now. Please try again.")
        if res.status_code != 401:
            return data
    return data


def signature():
    """The password every prompt needs: shortcode, passkey and time, joined and encoded."""
    now = timezone.localtime().strftime("%Y%m%d%H%M%S")
    raw = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{now}"
    return {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": base64.b64encode(raw.encode()).decode(),
        "Timestamp": now,
    }


def callback_url(ending):
    if settings.MPESA_CALLBACK_BASE and settings.MPESA_CALLBACK_SECRET:
        return (
            f"{settings.MPESA_CALLBACK_BASE}/api/fees/callback/"
            f"{settings.MPESA_CALLBACK_SECRET}/{ending}/"
        )
    # On your own computer Safaricom can't reach us, so we ask instead (see ask_status).
    # Addresses ending in .invalid never exist, so no payment details go to a stranger.
    return f"https://not-online-yet.invalid/{ending}"


def send_prompt(phone, amount, account):
    """Makes the M-Pesa PIN message appear on the phone. Returns the request's id."""
    data = post("/mpesa/stkpush/v1/processrequest", {
        **signature(),
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone,
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": phone,
        "CallBackURL": callback_url("stk"),
        "AccountReference": account[:12],
        "TransactionDesc": "School fees",
    })
    if str(data.get("ResponseCode")) != "0" or not data.get("CheckoutRequestID"):
        reason = data.get("errorMessage") or data.get("ResponseDescription") or "unknown reason"
        raise MpesaError(f"M-Pesa could not send the request: {reason}")
    return data["CheckoutRequestID"]


def ask_status(checkout_id):
    """Asks Safaricom about a prompt. Returns ("paid" | "failed" | "pending", message)."""
    data = post("/mpesa/stkpushquery/v1/query", {**signature(), "CheckoutRequestID": checkout_id})
    code = data.get("ResultCode", data.get("errorCode"))
    if code is None or str(code) in WAITING_CODES or "ResultCode" not in data:
        return "pending", ""
    if str(code) == "0":
        return "paid", ""
    friendly = {
        "1": "There was not enough money in the M-Pesa account.",
        "1032": "The request was cancelled on the phone.",
        "1037": "The phone did not answer. Check that it is on and has network.",
        "2001": "The M-Pesa PIN was wrong.",
    }
    return "failed", friendly.get(str(code), str(data.get("ResultDesc", "The payment failed."))[:200])


def register_paybill():
    """Tells Safaricom where to send payments made from the M-Pesa menu. Used at launch."""
    return post("/mpesa/c2b/v2/registerurl", {
        "ShortCode": settings.MPESA_SHORTCODE,
        "ResponseType": "Completed",
        "ConfirmationURL": callback_url("confirm"),
        "ValidationURL": callback_url("validate"),
    })
