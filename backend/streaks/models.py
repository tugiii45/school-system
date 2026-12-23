from django.conf import settings
from django.db import models

from assignments.models import Assignment
from school.models import Learner


class Excuse(models.Model):
    """A teacher excused a learner from one assignment, so it can't break the streak."""

    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="excuses")
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="excuses")
    given_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["assignment", "learner"], name="excuse_once")
        ]

    def __str__(self):
        return f"{self.learner} excused from {self.assignment}"


class BestStreak(models.Model):
    """The learner's longest streak ever. Badges come from this, so they are never lost.

    The current streak is not stored. It is worked out from the homework each time,
    so it is always right, even after a teacher excuses someone or changes a date.
    """

    learner = models.OneToOneField(Learner, on_delete=models.CASCADE, related_name="best_streak")
    length = models.PositiveIntegerField(default=0)
    # When the newest badge was earned, so parents can be told.
    badge_on = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"{self.learner}: {self.length}"
