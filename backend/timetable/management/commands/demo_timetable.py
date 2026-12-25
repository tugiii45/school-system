from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from school.management.commands.demo_school import PREFIX
from timetable.management.demo import fill_demo_timetable
from timetable.models import Lesson


class Command(BaseCommand):
    help = "Fills the timetable of the demo school. Your own classes are not changed."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("The demo school is only for development.")
        with transaction.atomic():
            count = fill_demo_timetable(PREFIX)
        if not count:
            raise CommandError("There are no demo classes without a timetable.")
        self.stdout.write(self.style.SUCCESS(
            f"Done: {count} classes have a timetable. {Lesson.objects.count()} lessons in total."))
