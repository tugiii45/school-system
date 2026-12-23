from uuid import uuid4

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from school.models import Classroom, Learner


def pdf_path(submission, filename):
    """A random name, so nothing about the child is in the file name."""
    return f"submissions/{uuid4().hex}.pdf"


def question_path(assignment, filename):
    return f"questions/{uuid4().hex}.pdf"


class Assignment(models.Model):
    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="assignments")
    subject = models.CharField(max_length=60)
    title = models.CharField(max_length=120)
    # The questions can be typed, attached as a PDF, or both.
    instructions = models.TextField(max_length=10000, blank=True)
    pdf = models.FileField(upload_to=question_path, blank=True)
    due_date = models.DateField()
    # Empty means the teacher gives comments only, without marks.
    max_marks = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1)]
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-due_date", "-id"]

    def __str__(self):
        return f"{self.subject}: {self.title}"

    @classmethod
    def for_learner(cls, learner):
        """The learner's class work, leaving out anything due before they joined."""
        return cls.objects.filter(
            classroom=learner.classroom_id, due_date__gte=learner.admitted_on
        )

    @classmethod
    def visible_to(cls, learner):
        """Current work, and anything handed in earlier, even in an old class."""
        handed_in = cls.objects.filter(id__in=learner.submissions.values("assignment"))
        return cls.for_learner(learner) | handed_in

    @property
    def is_past_due(self):
        return timezone.localdate() > self.due_date


class Submission(models.Model):
    """One learner's work for one assignment: typed text, a PDF, or both."""

    assignment = models.ForeignKey(
        Assignment, on_delete=models.CASCADE, related_name="submissions"
    )
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="submissions")
    text = models.TextField(max_length=20000, blank=True)
    pdf = models.FileField(upload_to=pdf_path, blank=True)
    submitted_at = models.DateTimeField()
    score = models.PositiveSmallIntegerField(null=True, blank=True)
    feedback = models.TextField(max_length=5000, blank=True)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    marked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-submitted_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "learner"], name="one_submission_per_learner"
            )
        ]

    def __str__(self):
        return f"{self.learner} for {self.assignment}"

    @property
    def is_late(self):
        """On time means any time on or before the due date, in Kenyan time."""
        return timezone.localdate(self.submitted_at) > self.assignment.due_date

    @property
    def can_replace(self):
        return self.marked_at is None and not self.assignment.is_past_due
