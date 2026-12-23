from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone

from school.models import Learner

MAX_TRIES = 5
LOCK_TIME = timedelta(minutes=15)


class StudentPin(models.Model):
    """The PIN that opens one learner's student view. A parent chooses it."""

    learner = models.OneToOneField(Learner, on_delete=models.CASCADE, related_name="pin")
    pin_hash = models.CharField(max_length=128)  # scrambled, like a password
    wrong_tries = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"PIN of {self.learner}"

    @classmethod
    def choose(cls, learner, pin):
        cls.objects.update_or_create(
            learner=learner,
            defaults={"pin_hash": make_password(pin), "wrong_tries": 0, "locked_until": None},
        )

    @property
    def is_locked(self):
        return self.locked_until is not None and self.locked_until > timezone.now()

    def check_pin(self, pin):
        """After 5 wrong tries the PIN is locked for 15 minutes."""
        correct = check_password(pin, self.pin_hash)
        self.wrong_tries = 0 if correct else self.wrong_tries + 1
        self.locked_until = None
        if self.wrong_tries >= MAX_TRIES:
            self.wrong_tries = 0
            self.locked_until = timezone.now() + LOCK_TIME
        self.save()
        return correct
