from django.conf import settings
from django.db import models
from django.utils import timezone


class School(models.Model):
    name = models.CharField(max_length=120, default="My School")
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=200, blank=True)
    motto = models.CharField(max_length=120, blank=True)
    # Shown on receipts, fee statements and report cards.
    logo = models.ImageField(upload_to="school/", blank=True)
    # Bank account and so on, one per line. Shown on fee statements.
    payment_details = models.TextField(max_length=400, blank=True)

    def __str__(self):
        return self.name

    @classmethod
    def get(cls):
        """The one school this system runs. Change this if you ever host many."""
        return cls.objects.order_by("id").first() or cls.objects.create()


class Term(models.Model):
    class Number(models.IntegerChoices):
        ONE = 1, "Term 1"
        TWO = 2, "Term 2"
        THREE = 3, "Term 3"

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="terms")
    year = models.PositiveIntegerField()
    number = models.PositiveSmallIntegerField(choices=Number.choices)
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(fields=["school", "year", "number"], name="one_of_each_term")
        ]

    def __str__(self):
        return f"{self.get_number_display()}, {self.year}"

    @classmethod
    def current(cls):
        today = timezone.localdate()
        return cls.objects.filter(start_date__lte=today, end_date__gte=today).first()

    @property
    def is_current(self):
        return self.start_date <= timezone.localdate() <= self.end_date


class Subject(models.Model):
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="subjects")
    name = models.CharField(max_length=60)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="one_of_each_subject")
        ]

    def __str__(self):
        return self.name


class Classroom(models.Model):
    """One stream, for example Grade 5 East. A grade with 3 streams has 3 of these."""

    class Grade(models.IntegerChoices):
        PP1 = -1, "PP1"
        PP2 = 0, "PP2"
        G1 = 1, "Grade 1"
        G2 = 2, "Grade 2"
        G3 = 3, "Grade 3"
        G4 = 4, "Grade 4"
        G5 = 5, "Grade 5"
        G6 = 6, "Grade 6"
        G7 = 7, "Grade 7"
        G8 = 8, "Grade 8"
        G9 = 9, "Grade 9"
        G10 = 10, "Grade 10"
        G11 = 11, "Grade 11"
        G12 = 12, "Grade 12"

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="classrooms")
    grade = models.SmallIntegerField(choices=Grade.choices)
    stream = models.CharField(max_length=30, blank=True, help_text="For example East or Blue")
    class_teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="classrooms",
        limit_choices_to={"role": "teacher"},
    )

    class Meta:
        ordering = ["grade", "stream"]
        constraints = [
            models.UniqueConstraint(fields=["school", "grade", "stream"], name="one_of_each_class")
        ]

    def __str__(self):
        return f"{self.get_grade_display()} {self.stream}".strip()


class SubjectTeacher(models.Model):
    """Who teaches one subject to one stream, for example Maths in Grade 5 East.

    The class teacher needs no links here: they can already handle every subject
    in their own class. One person can be both a class teacher and a subject teacher.
    """

    classroom = models.ForeignKey(
        Classroom, on_delete=models.CASCADE, related_name="subject_teachers"
    )
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="teachers")
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subjects_taught",
        limit_choices_to={"role": "teacher"},
    )

    class Meta:
        ordering = ["subject__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["classroom", "subject"], name="one_teacher_per_subject_and_class"
            )
        ]

    def __str__(self):
        return f"{self.subject}, {self.classroom}: {self.teacher}"


class Learner(models.Model):
    class Gender(models.TextChoices):
        FEMALE = "F", "Female"
        MALE = "M", "Male"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        TRANSFERRED = "transferred", "Transferred"
        COMPLETED = "completed", "Completed"

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="learners")
    admission_number = models.CharField(max_length=20)
    first_name = models.CharField(max_length=60)
    middle_name = models.CharField(max_length=60, blank=True)
    last_name = models.CharField(max_length=60)
    gender = models.CharField(max_length=1, choices=Gender.choices)
    date_of_birth = models.DateField(null=True, blank=True)
    kemis_number = models.CharField(max_length=30, blank=True, help_text="The learner's UPI")
    # PROTECT: a class that still has learners can't be deleted.
    classroom = models.ForeignKey(
        Classroom, on_delete=models.PROTECT, null=True, blank=True, related_name="learners"
    )
    # When the learner moved into this class. Empty means since they were admitted.
    class_since = models.DateField(null=True, blank=True, editable=False)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.ACTIVE)
    admitted_on = models.DateField(default=timezone.localdate)
    parents = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="Guardianship", related_name="children"
    )

    class Meta:
        ordering = ["first_name", "last_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["school", "admission_number"], name="one_of_each_admission_number"
            )
        ]

    def __str__(self):
        return f"{self.full_name} ({self.admission_number})"

    def save(self, *args, **kwargs):
        if self.pk:
            old_class = Learner.objects.values_list("classroom", flat=True).get(pk=self.pk)
            if old_class != self.classroom_id:
                self.class_since = timezone.localdate()
        super().save(*args, **kwargs)

    @property
    def in_class_since(self):
        return max(self.admitted_on, self.class_since or self.admitted_on)

    @property
    def full_name(self):
        return " ".join(n for n in (self.first_name, self.middle_name, self.last_name) if n)


class Guardianship(models.Model):
    """Links one parent to one learner. This link is what lets a parent see a child."""

    class Relationship(models.TextChoices):
        MOTHER = "mother", "Mother"
        FATHER = "father", "Father"
        GUARDIAN = "guardian", "Guardian"

    learner = models.ForeignKey(Learner, on_delete=models.CASCADE, related_name="guardianships")
    parent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="guardianships",
        limit_choices_to={"role": "parent"},
    )
    relationship = models.CharField(max_length=10, choices=Relationship.choices)
    # Empty until the parent agrees to the school using the child's data here.
    consent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["learner", "parent"], name="link_parent_once")
        ]

    def __str__(self):
        return f"{self.parent} is {self.get_relationship_display().lower()} of {self.learner}"


class Notice(models.Model):
    class Audience(models.TextChoices):
        EVERYONE = "everyone", "Everyone"
        STAFF = "staff", "Staff only"
        PARENTS = "parents", "Parents only"

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="notices")
    title = models.CharField(max_length=120)
    body = models.TextField()
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.EVERYONE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
