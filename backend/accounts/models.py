from django.db import models
from django.contrib.auth.models import AbstractUser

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
