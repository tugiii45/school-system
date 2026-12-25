import re
import secrets
from datetime import timedelta
from hmac import compare_digest

import pyotp
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from django.utils.crypto import salted_hmac

# Create your models here.

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN= "admin", "Administrator"
        TEACHER = "teacher", "Teacher"
        BURSAR = "bursar", "Bursar"
        PARENT = "parent", "Parent"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PARENT)
    phone = models.CharField(max_length=15, blank=True)
    # True while they still use a password that the office gave them.
    must_change_password = models.BooleanField(default=False)


class LoginTry(models.Model):
    """Counts wrong logins. See login.py."""

    key = models.CharField(max_length=170, unique=True)
    count = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(default=timezone.now)


class TwoStep(models.Model):
    """2-step verification for one account, with Google Authenticator or a similar app.

    The app and Django share a secret key. Both turn the key and the time into
    the same 6 numbers, which change every 30 seconds.
    """

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="two_step")
    secret = models.CharField(max_length=64)
    # Empty until they type a first correct code. Until then it is not used.
    confirmed_at = models.DateTimeField(null=True, blank=True)
    # The time slot of the last code used, so that nobody can use the same code again.
    last_slot = models.BigIntegerField(default=0)

    @property
    def is_on(self):
        return self.confirmed_at is not None

    def accepts(self, code):
        """True for a fresh code from the app, or an unused recovery code."""
        code = re.sub(r"[\s-]", "", str(code)).lower()
        if re.fullmatch(r"[0-9]{6}", code):
            return self._accepts_app_code(code)
        used, _ = self.recovery_codes.filter(hash=RecoveryCode.scramble(code)).delete()
        return used > 0

    def _accepts_app_code(self, code):
        totp, now = pyotp.TOTP(self.secret), timezone.now()
        # One slot early or late is fine, because phone clocks are not exact.
        for seconds in (0, -30, 30):
            moment = now + timedelta(seconds=seconds)
            slot = totp.timecode(moment)
            if compare_digest(totp.at(moment), code):
                return bool(
                    TwoStep.objects.filter(pk=self.pk, last_slot__lt=slot).update(last_slot=slot)
                )
        return False

    def new_recovery_codes(self):
        """Makes 8 codes for the day the phone is lost. They can be read only now."""
        letters = "abcdefghjkmnpqrstuvwxyz23456789"
        codes = ["".join(secrets.choice(letters) for _ in range(10)) for _ in range(8)]
        self.recovery_codes.all().delete()
        RecoveryCode.objects.bulk_create(
            RecoveryCode(two_step=self, hash=RecoveryCode.scramble(c)) for c in codes
        )
        return [f"{c[:5]}-{c[5:]}" for c in codes]


class RecoveryCode(models.Model):
    """Works once, instead of the code from the phone. Only a scrambled copy is kept."""

    two_step = models.ForeignKey(TwoStep, on_delete=models.CASCADE, related_name="recovery_codes")
    hash = models.CharField(max_length=64)

    @staticmethod
    def scramble(code):
        return salted_hmac("recovery-code", code, algorithm="sha256").hexdigest()


class PasswordCode(models.Model):
    """A code sent by SMS to someone who forgot their password. See forgot.py."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="password_code")
    hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now)
