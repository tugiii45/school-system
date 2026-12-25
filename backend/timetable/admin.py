from django.contrib import admin

from .models import Lesson, Period

admin.site.register([Period, Lesson])
