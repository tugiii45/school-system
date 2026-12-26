from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from school.enrol import clean_phone
from school.models import School
from sms import provider, services


class Command(BaseCommand):
    help = "Shows how SMS is set up, and sends one test SMS to SMS_TEST_NUMBER."

    def handle(self, *args, **options):
        mode = services.mode()
        if mode == "practice":
            self.stdout.write(
                "Practice mode: messages are only saved in the app. For real ones, put "
                "SMS_SERVICE=africastalking or SMS_SERVICE=mobilesasa in backend/.env.")
            return
        if mode == "blocked":
            raise CommandError(
                "Real sending is blocked. Put your own phone in SMS_TEST_NUMBER in backend/.env, "
                "for example SMS_TEST_NUMBER=0712345678.")
        if mode == "live":
            self.stdout.write(self.style.WARNING(
                "Live: messages go to real parents. Set SMS_TEST_NUMBER to send a test."))
            return
        phone = clean_phone(settings.SMS_TEST_NUMBER)
        if not phone:
            raise CommandError(
                "Put the number of the pretend phone in SMS_TEST_NUMBER in backend/.env, "
                "for example SMS_TEST_NUMBER=0712345678.")
        sandbox = mode == "sandbox"
        self.stdout.write(
            f"Sandbox: sending one to the pretend phone {phone}..." if sandbox
            else f"Test mode: every SMS goes to {phone}. Sending one now...")
        name = services.plain(School.get().name)
        try:
            reference = provider.send(phone, f"{name}: this is a test. Your SMS settings work.")
        except provider.SmsProblem as problem:
            raise CommandError(str(problem))
        self.stdout.write(self.style.SUCCESS(
            f"{provider.company()} accepted it ({reference}). " + (
                "Look at the simulator on their website." if sandbox
                else "It should reach your phone in a minute.")))
