from django.contrib import admin

from .models import StudentPin


@admin.register(StudentPin)
class StudentPinAdmin(admin.ModelAdmin):
    """Deleting a PIN here lets the parent choose a new one."""

    list_display = ("learner", "wrong_tries", "locked_until")
    exclude = ("pin_hash",)
    readonly_fields = ("learner",)

    def has_add_permission(self, request):
        return False
