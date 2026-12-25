from django.conf import settings
from django.db import models
from django.utils import timezone

from school.models import Learner


class SmsSettings(models.Model):
    """One row, changed by the administrator: which messages the school sends."""

    absence = models.BooleanField(default=True)
    payment = models.BooleanField(default=True)
    reminder = models.BooleanField(default=True)
    reset = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "sms settings"

    @classmethod
    def get(cls):
        return cls.objects.get_or_create(pk=1)[0]


class SmsMessage(models.Model):
    """Every SMS the app made, and what happened to it."""

    class Kind(models.TextChoices):
        ABSENCE = "absence", "Absence"
        ARRIVED = "arrived", "At school after all"
        PAYMENT = "payment", "Payment received"
        REMINDER = "reminder", "Fee reminder"
        RESET = "reset", "Password code"

    class Status(models.TextChoices):
        WAITING = "waiting", "Waiting"
        SENDING = "sending", "Sending"
        PRACTICE = "practice", "Practice only"
        SENT = "sent", "Sent"  # the SMS company took it. The phone may still be off.
        FAILED = "failed", "Not sent"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    # Empty when an absent child has no parent in the system.
    person = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    learner = models.ForeignKey(Learner, on_delete=models.SET_NULL, null=True, related_name="+")
    # The school day that an absence message is about.
    about = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=10, blank=True)
    # Where it really went. While testing, that is your own phone.
    sent_to = models.CharField(max_length=10, blank=True)
    text = models.CharField(max_length=480)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)
    problem = models.CharField(max_length=200, blank=True)
    reference = models.CharField(max_length=60, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.get_kind_display()} to {self.phone}: {self.get_status_display()}"

    @property
    def parts(self):
        """A long text is charged as several SMS."""
        return 1 if len(self.text) <= 160 else -(-len(self.text) // 153)

    @property
    def can_retry(self):
        if self.status != "failed" or not self.person_id or self.kind == "reset":
            return False
        # "Absent today" makes no sense tomorrow.
        return self.about is None or self.about == timezone.localdate()
