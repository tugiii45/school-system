from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from school.models import Classroom, Learner, School, Subject, Term


class Level(models.Model):
    """One of the 4 levels. The administrator sets the lowest percentage for each."""

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="levels")
    position = models.PositiveSmallIntegerField()  # 1 is the highest
    code = models.CharField(max_length=5)
    name = models.CharField(max_length=40)
    min_percent = models.PositiveSmallIntegerField(validators=[MaxValueValidator(100)])

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["school", "position"], name="one_level_per_position")
        ]

    def __str__(self):
        return f"{self.name} ({self.min_percent}% and above)"


class Exam(models.Model):
    """For example Mid Term. Parents see its marks only after it is published."""

    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name="exams")
    name = models.CharField(max_length=60)
    is_published = models.BooleanField(default=False)

    class Meta:
        ordering = ["-term__start_date", "id"]
        constraints = [
            models.UniqueConstraint(fields=["term", "name"], name="one_exam_name_per_term")
        ]

    def __str__(self):
        return f"{self.name}, {self.term}"


class MarkSheet(models.Model):
    """The marks of one stream in one subject of one exam."""

    exam = models.ForeignKey(Exam, on_delete=models.PROTECT, related_name="sheets")
    classroom = models.ForeignKey(Classroom, on_delete=models.PROTECT, related_name="mark_sheets")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="mark_sheets")
    out_of = models.PositiveSmallIntegerField(
        default=100, validators=[MinValueValidator(1), MaxValueValidator(1000)]
    )
    saved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["exam", "classroom", "subject"], name="one_sheet_per_class_and_subject"
            )
        ]

    def __str__(self):
        return f"{self.subject}, {self.classroom}, {self.exam}"


class Mark(models.Model):
    """One learner's mark. No score means the learner was absent for the exam."""

    sheet = models.ForeignKey(MarkSheet, on_delete=models.CASCADE, related_name="marks")
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="marks")
    score = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["sheet", "learner"], name="one_mark_per_learner")
        ]

    def __str__(self):
        return f"{self.learner}: {'absent' if self.score is None else self.score}"


class ReportComment(models.Model):
    """What the class teacher and the head write on a learner's report card."""

    term = models.ForeignKey(Term, on_delete=models.CASCADE, related_name="report_comments")
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="report_comments")
    teacher_comment = models.CharField(max_length=300, blank=True)
    head_comment = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["term", "learner"], name="one_report_per_term")
        ]

    def __str__(self):
        return f"{self.learner}, {self.term}"
