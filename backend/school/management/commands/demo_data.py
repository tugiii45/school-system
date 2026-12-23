"""Fills the system with made-up people so you can try every role.

    python manage.py demo_data
"""

import secrets

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from school.models import Classroom, Guardianship, Learner, Notice, School


class Command(BaseCommand):
    help = "Adds made-up classes, learners and accounts for testing."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is only for development.")
        if User.objects.filter(username__startswith="demo_").exists():
            raise CommandError("The demo data has already been added.")

        school = School.get()
        password = secrets.token_urlsafe(8)

        def account(username, first, last, role):
            return User.objects.create_user(
                username, password=password, first_name=first, last_name=last,
                role=role, phone="0700000000",
            )

        teachers = [
            account("demo_teacher1", "Grace", "Demo", "teacher"),
            account("demo_teacher2", "Peter", "Demo", "teacher"),
        ]
        account("demo_bursar", "Asha", "Demo", "bursar")
        parents = [
            account("demo_parent1", "Wanjiku", "Demo", "parent"),
            account("demo_parent2", "Otieno", "Demo", "parent"),
        ]
        classes = [
            Classroom.objects.get_or_create(
                school=school, grade=grade, stream="Demo", defaults={"class_teacher": teacher}
            )[0]
            for grade, teacher in zip((4, 7), teachers)
        ]
        people = [
            ("Amina", "Hassan", "F", 0, 0), ("Brian", "Kamau", "M", 1, 0),
            ("Cynthia", "Achieng", "F", 0, 1), ("David", "Kiptoo", "M", 1, 1),
            ("Esther", "Mwende", "F", 0, None), ("Felix", "Mutua", "M", 1, None),
        ]
        for i, (first, last, gender, room, parent) in enumerate(people, start=1):
            learner = Learner.objects.create(
                school=school, admission_number=f"DEMO{i:03}", first_name=first,
                last_name=last, gender=gender, classroom=classes[room],
            )
            if parent is not None:
                Guardianship.objects.create(
                    learner=learner, parent=parents[parent], relationship="guardian"
                )
        Notice.objects.create(
            school=school, title="Welcome", body="This is a demo notice for everyone."
        )
        self.stdout.write(self.style.SUCCESS("Demo data added. Log in with any of these:"))
        self.stdout.write("  demo_teacher1, demo_teacher2, demo_bursar, demo_parent1, demo_parent2")
        self.stdout.write(f"  Password for all of them: {password}")
