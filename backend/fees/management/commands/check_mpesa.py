"""Checks your M-Pesa settings, then asks about payments still waiting for an answer.

    python manage.py check_mpesa
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from fees import mpesa, services
from fees.models import StkRequest


class Command(BaseCommand):
    help = "Checks the M-Pesa settings and any payments still waiting."

    def handle(self, *args, **options):
        if not mpesa.is_ready():
            raise CommandError("Some M-Pesa values are missing in backend/.env. See .env.example.")
        try:
            mpesa.get_token(fresh=True)
        except mpesa.MpesaError as err:
            raise CommandError(str(err))
        mode = "TEST money (sandbox)" if mpesa.is_test() else "REAL money (production)"
        self.stdout.write(self.style.SUCCESS(f"Connected to Safaricom. Using {mode}."))
        recent = timezone.now() - timedelta(days=2)
        for stk in StkRequest.objects.filter(status="pending", created_at__gte=recent):
            try:
                self.stdout.write(f"{stk.learner}: {services.check_prompt(stk).get_status_display()}")
            except mpesa.MpesaError as err:
                self.stdout.write(f"{stk.learner}: {err}")
