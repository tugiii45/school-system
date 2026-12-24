"""Checks every login, for the app and for Django's own /admin/ page.

1. Too many wrong tries: the account pauses.
2. With 2-step verification on: a code from the phone is needed too.
"""

from datetime import timedelta

from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone

from .models import LoginTry


class LoginRefused(Exception):
    """The message is for the person. "needs_code" asks the page for the 6-digit code."""

    def __init__(self, message, needs_code=False, paused=False):
        super().__init__(message)
        self.needs_code = needs_code
        self.paused = paused


def password_key(username):
    return f"password:{username.strip().lower()[:150]}"


def code_key(user):
    return f"code:{user.pk}"


def count_try(key, limit, minutes):
    """Counts one try, and refuses it during a pause. Returns how many tries are left.

    It counts before the password is checked, so many tries at the same moment can't get past.
    """
    now = timezone.now()
    with transaction.atomic():
        LoginTry.objects.filter(started_at__lt=now - timedelta(days=1)).delete()
        LoginTry.objects.get_or_create(key=key)
        row = LoginTry.objects.select_for_update().get(key=key)
        if row.started_at < now - timedelta(minutes=minutes):
            row.count, row.started_at = 0, now
        if row.count < limit:
            row.count += 1
            if row.count == limit:
                row.started_at = now  # the pause starts now
            row.save()
            return limit - row.count
        wait = row.started_at + timedelta(minutes=minutes) - now
    raise LoginRefused(pause_text(int(wait.total_seconds() // 60) + 1), paused=True)


def pause_text(minutes):
    unit = "minute" if minutes == 1 else "minutes"
    return f"Too many wrong tries. Wait {minutes} {unit}, or ask the school office."


def forget_tries(key):
    LoginTry.objects.filter(key=key).delete()


def wrong(text, left, minutes, needs_code=False):
    if left == 0:
        return LoginRefused(pause_text(minutes), needs_code, paused=True)
    if left <= 2:
        text = f"{text} {left} {'try' if left == 1 else 'tries'} left."
    return LoginRefused(text, needs_code)


def check_login(username, password, code="", request=None):
    """Returns the user, or raises LoginRefused."""
    key = password_key(username)
    left = count_try(key, limit=5, minutes=15)
    user = authenticate(request, username=username, password=password)
    if not user:
        raise wrong("Wrong username or password.", left, 15)
    forget_tries(key)

    step = getattr(user, "two_step", None)
    if step and step.is_on:
        if not code:
            raise LoginRefused("Type the code from your authenticator app.", needs_code=True)
        # Counted apart from the password: whoever gets here already knows it.
        left = count_try(code_key(user), limit=5, minutes=60)
        if not step.accepts(code):
            raise wrong("That code is not right.", left, 60, needs_code=True)
        forget_tries(code_key(user))
    return user
