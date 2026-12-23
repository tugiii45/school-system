from django.contrib import admin

from .models import HelperSettings

# The chats are not listed here on purpose. The app shows each one only to the
# people who should read it.
admin.site.register(HelperSettings)
