from django.contrib import admin

from .models import AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("date", "learner", "classroom", "status", "marked_by")
    list_filter = ("status", "classroom")
    date_hierarchy = "date"
    search_fields = ("learner__first_name", "learner__last_name", "learner__admission_number")
