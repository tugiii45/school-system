"""Tells Safaricom where to send Paybill payments. Run once, when the site is online.

    python manage.py register_paybill
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from fees import mpesa


class Command(BaseCommand):
    help = "Registers this site with Safaricom for Paybill payments."

    def handle(self, *args, **options):
        if not (settings.MPESA_CALLBACK_BASE.startswith("https://") and settings.MPESA_CALLBACK_SECRET):
            raise CommandError("First set MPESA_CALLBACK_BASE (https) and MPESA_CALLBACK_SECRET in .env.")
        try:
            data = mpesa.register_paybill()
        except mpesa.MpesaError as err:
            raise CommandError(str(err))
        self.stdout.write(str(data.get("ResponseDescription") or data.get("errorMessage") or data))
