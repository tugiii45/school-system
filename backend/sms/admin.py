from django.contrib import admin

from .models import SmsSettings

# The messages are shown in the app, on the SMS page.
admin.site.register(SmsSettings)
