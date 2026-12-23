from django.contrib import admin

from .models import Charge, FeeItem, Payment, PaymentLog, StkRequest


class ReadOnlyAdmin(admin.ModelAdmin):
    """Money records can be looked at here, but not changed behind the bursar's back."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register([FeeItem, Charge, Payment, PaymentLog, StkRequest], ReadOnlyAdmin)
