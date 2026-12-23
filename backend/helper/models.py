from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from assignments.models import Assignment
from school.models import Guardianship, Learner


class HelperSettings(models.Model):
    """One row, changed by the administrator."""

    is_on = models.BooleanField(default=True)
    daily_limit = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(1), MaxValueValidator(100)]
    )

    class Meta:
        verbose_name_plural = "helper settings"

    @classmethod
    def get(cls):
        return cls.objects.get_or_create(pk=1)[0]


class HelperPermission(models.Model):
    """A parent's yes to the AI helper for one child. No row means no."""

    link = models.OneToOneField(
        Guardianship, on_delete=models.CASCADE, related_name="helper_permission"
    )
    given_at = models.DateTimeField(auto_now_add=True)


class Question(models.Model):
    """One question from a child, with the helper's answer."""

    assignment = models.ForeignKey(
        Assignment, on_delete=models.CASCADE, related_name="helper_questions"
    )
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="helper_questions")
    question = models.TextField(max_length=1000)
    # Empty while the AI is still thinking.
    answer = models.TextField(blank=True)
    asked_at = models.DateTimeField(default=timezone.now)
    # The child wrote something that an adult should look at, such as being hurt.
    is_worrying = models.BooleanField(default=False)
    followed_up_at = models.DateTimeField(null=True, blank=True)
    followed_up_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["asked_at", "id"]

    def __str__(self):
        return f"{self.learner}, {timezone.localdate(self.asked_at)}"

    @classmethod
    def ordinary(cls):
        """Answered homework questions: what teachers, parents and the child can read back."""
        return cls.objects.filter(is_worrying=False).exclude(answer="")

    @classmethod
    def worries_for(cls, user):
        """Worrying messages go only to the administrator and the child's class teacher.

        Parents are left out on purpose: the message may be about someone at home.
        """
        worries = cls.objects.filter(is_worrying=True)
        if user.role == "admin":
            return worries
        return worries.filter(learner__classroom__class_teacher=user)
