from django.contrib import admin

from .models import Exam, Level, Mark, MarkSheet, ReportComment

admin.site.register([Level, Exam, ReportComment])


class MarkInline(admin.TabularInline):
    model = Mark
    extra = 0


@admin.register(MarkSheet)
class MarkSheetAdmin(admin.ModelAdmin):
    list_display = ("exam", "classroom", "subject", "saved_by", "updated_at")
    list_filter = ("exam", "classroom", "subject")
    inlines = [MarkInline]
