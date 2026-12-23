from django.contrib import admin

from .models import Classroom, Guardianship, Learner, Notice, School, Subject, SubjectTeacher, Term

admin.site.register([School, Term, Subject, Classroom, SubjectTeacher, Notice])


class GuardianshipInline(admin.TabularInline):
    model = Guardianship
    extra = 0


@admin.register(Learner)
class LearnerAdmin(admin.ModelAdmin):
    list_display = ("admission_number", "full_name", "classroom", "status")
    list_filter = ("status", "classroom")
    search_fields = ("admission_number", "first_name", "last_name")
    inlines = [GuardianshipInline]
