from django.contrib import admin

from .models import Assignment, Submission


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "classroom", "due_date")
    list_filter = ("classroom", "subject")
    exclude = ("pdf",)  # files have no public link


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("learner", "assignment", "submitted_at", "score", "marked_at")
    list_filter = ("assignment__classroom",)
    exclude = ("pdf",)  # files have no public link
