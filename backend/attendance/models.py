from django.conf import settings
from django.db import models

from school.models import Classroom, Learner


class AttendanceRecord(models.Model):
    """One learner on one day."""

    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        LATE = "late", "Late"
        ABSENT = "absent", "Absent"
        EXCUSED = "excused", "Excused"  # away with permission, for example sick

    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="attendance")
    # The class on that day. It stays the same if the learner later changes class.
    classroom = models.ForeignKey(
        Classroom, on_delete=models.SET_NULL, null=True, related_name="attendance"
    )
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices)
    note = models.CharField(max_length=200, blank=True)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(fields=["learner", "date"], name="mark_learner_once_a_day")
        ]

    def __str__(self):
        return f"{self.learner}: {self.get_status_display()} on {self.date}"
