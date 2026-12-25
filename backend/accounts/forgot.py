"""Forgot your password? A code goes to the phone number that the school has.

The answers never show whether an account exists. Otherwise anyone could find out
who has a child at this school.
"""

import secrets
from datetime import timedelta
from hmac import compare_digest

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework import serializers
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from school.enrol import clean_phone
from sms.messages import password_code
from sms.models import SmsSettings
from sms.services import mode

from .login import LoginRefused, count_try, forget_tries, password_key
from .models import PasswordCode, User

MINUTES = 10  # how long a code works


def is_on():
    return SmsSettings.get().reset and mode() != "blocked"


def find_user(username):
    """By username. Parents may type their phone number in any way, such as +254 712 345 678."""
    name = username.strip()
    users = User.objects.filter(is_active=True)
    return users.filter(username=name).first() or users.filter(username=clean_phone(name) or name).first()


def key_for(user, username):
    return f"user:{user.pk}" if user else f"name:{username.strip().lower()[:100]}"


def may_use_sms(user):
    """A stolen SIM card must not be enough to open the money or the whole school.

    Administrators and bursars can use this only with 2-step verification on, because
    then the login still asks for the code from their authenticator app.
    """
    if not clean_phone(user.phone):
        return False
    if user.role in ("admin", "bursar") or user.is_staff or user.is_superuser:
        step = getattr(user, "two_step", None)
        return step is not None and step.is_on
    return True


def scramble(user, code):
    return salted_hmac("password-code", f"{user.pk}:{code}", algorithm="sha256").hexdigest()


class ForgotThrottle(AnonRateThrottle):
    scope = "forgot"
    rate = "30/hour"


class PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def throttled(self, request, wait):
        raise Throttled(detail="Too many tries. Wait an hour, or ask the school office.")


class ForgotSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)


class ResetSerializer(ForgotSerializer):
    code = serializers.CharField(max_length=20)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)


class ForgotView(PublicView):
    """GET: is this switched on? POST: send a code."""

    def get_throttles(self):
        return [ForgotThrottle()] if self.request.method == "POST" else []

    def get(self, request):
        return Response({"on": is_on(), "practice": mode() == "practice"})

    def post(self, request):
        form = ForgotSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        if not is_on():
            raise ValidationError("Ask the school office for a new password.")
        username = form.validated_data["username"]
        user = find_user(username)
        try:
            count_try(f"forgot:{key_for(user, username)}", limit=3, minutes=60)
        except LoginRefused:
            raise Throttled(detail="You have asked for several codes. Wait an hour, or ask the school office.")
        if user and may_use_sms(user):
            code = f"{secrets.randbelow(1_000_000):06}"
            PasswordCode.objects.update_or_create(  # an older code stops working
                user=user, defaults={"hash": scramble(user, code), "created_at": timezone.now()})
            password_code(user, code)
        return Response({})


class ResetView(PublicView):
    """Checks the code and saves the new password. Logging in comes after, with 2-step if it is on."""

    throttle_classes = [ForgotThrottle]

    def post(self, request):
        form = ResetSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        username, new = form.validated_data["username"], form.validated_data["new_password"]
        code = "".join(form.validated_data["code"].split())
        if not is_on():
            raise ValidationError("Ask the school office for a new password.")
        user = find_user(username)
        tries = f"forgot-code:{key_for(user, username)}"
        try:
            # Counted before the check, so many tries at the same moment can't get past.
            count_try(tries, limit=5, minutes=60)
        except LoginRefused:
            raise Throttled(detail="Too many wrong codes. Wait an hour, or ask the school office.")

        fresh = timezone.now() - timedelta(minutes=MINUTES)
        saved = PasswordCode.objects.filter(user=user, created_at__gte=fresh).first() if user else None
        if not (saved and may_use_sms(user) and compare_digest(saved.hash, scramble(user, code))):
            raise ValidationError({"detail": "That code is not right, or it is too old."})
        forget_tries(tries)
        try:
            validate_password(new, user)
        except DjangoValidationError as error:
            raise ValidationError({"new_password": error.messages})  # the code still works
        with transaction.atomic():
            if not PasswordCode.objects.filter(pk=saved.pk, hash=saved.hash).delete()[0]:
                raise ValidationError({"detail": "That code was already used. Ask for a new one."})
            user.set_password(new)  # logs out every device, see SIMPLE_JWT
            user.must_change_password = False
            user.save(update_fields=["password", "must_change_password"])
        forget_tries(password_key(user.username))  # ends a pause
        return Response({"username": user.username})
