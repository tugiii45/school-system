from django import forms
from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.admin import UserAdmin
from .login import LoginRefused, check_login
from .models import User
# Register your models here.

@admin.register(User)

class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "role", "is_active")
    fieldsets = UserAdmin.fieldsets + (("School", {"fields": ("role", "phone")}),)


class AdminLoginForm(AdminAuthenticationForm):
    """The /admin/ page follows the same login rules as the app."""

    code = forms.CharField(label="Code (only with 2-step verification)", required=False, max_length=20)

    def clean(self):
        data = self.cleaned_data
        if data.get("username") and data.get("password"):
            try:
                self.user_cache = check_login(
                    data["username"], data["password"], data.get("code", ""), self.request
                )
            except LoginRefused as no:
                raise forms.ValidationError(str(no))
            self.confirm_login_allowed(self.user_cache)
        return data


admin.site.login_form = AdminLoginForm
admin.site.login_template = "accounts/admin_login.html"
