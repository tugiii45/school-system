from django.db import models

from school.models import Classroom, School, Subject


class Period(models.Model):
    """One part of the school day, the same from Monday to Friday: a lesson or a break."""

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="periods")
    name = models.CharField(max_length=30)
    start = models.TimeField()
    end = models.TimeField()
    is_break = models.BooleanField(default=False)

    class Meta:
        ordering = ["start"]

    def __str__(self):
        return f"{self.name}, {self.start:%H:%M} to {self.end:%H:%M}"


class Lesson(models.Model):
    """What one class does in one period of the week.

    The teacher is not saved here. It is the subject teacher from the Classes page, or
    else the class teacher. When that changes, every timetable is right at once.
    """

    class Day(models.IntegerChoices):
        MONDAY = 1, "Monday"
        TUESDAY = 2, "Tuesday"
        WEDNESDAY = 3, "Wednesday"
        THURSDAY = 4, "Thursday"
        FRIDAY = 5, "Friday"

    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="lessons")
    day = models.PositiveSmallIntegerField(choices=Day.choices)
    period = models.ForeignKey(Period, on_delete=models.CASCADE, related_name="lessons")
    # Either a subject, or a title for something else, such as Assembly or Games.
    subject = models.ForeignKey(
        Subject, on_delete=models.PROTECT, null=True, blank=True, related_name="lessons"
    )
    title = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["day", "period__start"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "day", "period"], name="one_lesson_at_a_time")
        ]

    def __str__(self):
        return f"{self.classroom}, {self.get_day_display()}, {self.period.name}: {self.name}"

    @property
    def name(self):
        return self.subject.name if self.subject else self.title
