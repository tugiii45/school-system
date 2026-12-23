"""Pretends that someone paid the Paybill from their M-Pesa menu. For testing only.

    python manage.py pretend_paybill DEMO001 500
    python manage.py pretend_paybill WRONG99 500
"""

import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from fees import mpesa, services


class Command(BaseCommand):
    help = "Adds a pretend Paybill payment."

    def add_arguments(self, parser):
        parser.add_argument("account", help="the admission number the parent types")
        parser.add_argument("amount", type=int)

    def handle(self, *args, account, amount, **options):
        if not settings.DEBUG or not mpesa.is_test():
            raise CommandError("This is only for testing.")
        payment = services.paybill_received({
            "TransID": "TEST" + secrets.token_hex(3).upper(), "TransAmount": str(amount),
            "TransTime": timezone.localtime().strftime("%Y%m%d%H%M%S"),
            "BillRefNumber": account, "FirstName": "Test", "LastName": "Payer",
        })
        if not payment:
            raise CommandError("The amount must be 1 or more.")
        self.stdout.write(self.style.SUCCESS(f"{payment} for {payment.learner or 'nobody yet: see Payments, Unmatched'}"))
