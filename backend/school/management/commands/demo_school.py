"""Fills the system with a whole made-up school.

    python manage.py demo_school          adds the school
    python manage.py demo_school --undo   puts the database back as it was before

Your own records are not changed. A copy of the database is made first.
"""

import random
import secrets
import sqlite3
from datetime import datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import User
from assignments.models import Assignment, Submission
from attendance.models import AttendanceRecord
from fees.models import Charge, FeeItem, Payment, PaymentLog
from helper.models import HelperPermission, Question
from helper.safety import SAFE_REPLY
from results.models import Exam, Mark, MarkSheet, ReportComment
from school.management import demo_content as content
from school.models import (
    Classroom,
    Guardianship,
    Learner,
    Notice,
    School,
    Subject,
    SubjectTeacher,
    Term,
)
from streaks.models import BestStreak
from streaks.rules import save_best
from students.models import StudentPin
from timetable.management.demo import fill_demo_timetable

PREFIX = "DS-"  # every made-up admission number starts with this
PIN = "2468"
# The first pair you have not used yourself, so your own classes are left alone.
STREAMS = [("East", "West"), ("North", "South"), ("Blue", "Green"), ("Simba", "Chui")]
GRADES = range(-1, 10)  # PP1 to Grade 9
SPECIALISTS = {
    "maths": "Mathematics", "english": "English", "kiswahili": "Kiswahili",
    "science": "Science and Technology", "social": "Social Studies", "agriculture": "Agriculture",
}


class Command(BaseCommand):
    help = "Adds a whole made-up school, for testing and showing people."

    def add_arguments(self, parser):
        parser.add_argument("--undo", action="store_true", help="go back to before the demo school")
        parser.add_argument("--yes", action="store_true", help="don't ask before undoing")

    def handle(self, *args, undo, yes, **options):
        if not settings.DEBUG:
            raise CommandError("The demo school is only for development.")
        if undo:
            return self.undo(yes)
        if Learner.objects.filter(admission_number__startswith=PREFIX).exists():
            raise CommandError("The demo school is already there. To remove it, add --undo.")
        self.backup()
        self.stdout.write("Building the school. This can take a minute...")
        with transaction.atomic():
            password = self.build()
        self.report(password)

    # --- the safety copy

    @property
    def copy(self):
        return Path(settings.BASE_DIR) / "before-demo-school.sqlite3"

    def is_file(self):
        return connection.vendor == "sqlite" and Path(str(connection.settings_dict["NAME"])).is_file()

    def backup(self):
        if self.is_file():
            connection.ensure_connection()
            with sqlite3.connect(self.copy) as target:
                connection.connection.backup(target)
            target.close()

    def undo(self, yes):
        if not self.is_file() or not self.copy.exists():
            raise CommandError("There is no saved copy to go back to.")
        if not yes:
            self.stdout.write("Everything saved since you added the demo school will be lost.")
            if input("Type yes to go back: ").strip().lower() != "yes":
                raise CommandError("Nothing was changed.")
        connection.ensure_connection()
        source = sqlite3.connect(self.copy)
        source.backup(connection.connection)
        source.close()
        self.copy.unlink()
        self.stdout.write(self.style.SUCCESS("Done. Now run: python manage.py migrate"))

    # --- the school

    def build(self):
        self.rng = random.Random(2026)  # the same school every time
        self.now = timezone.now()
        self.today = timezone.localdate()
        self.school = School.get()
        password = secrets.token_urlsafe(8)
        self.password_hash = make_password(password)  # once, because it is slow on purpose
        self.term = self.find_term()
        self.days = [
            d for d in (self.today - timedelta(days=n) for n in range(34, -1, -1))
            if d.weekday() < 5 and d >= self.term.start_date
        ]
        self.subjects = {
            name: Subject.objects.get_or_create(school=self.school, name=name)[0]
            for name in sorted({*content.UPPER, *content.JUNIOR})
        }
        self.add_staff_and_classes()
        self.add_families()
        self.add_attendance()
        self.add_homework()
        self.add_results()
        self.add_fees()
        self.add_helper_chats()
        fill_demo_timetable(PREFIX)
        for title, body, audience in content.NOTICES:
            notice = Notice.objects.create(
                school=self.school, title=title, body=body, audience=audience)
            Notice.objects.filter(pk=notice.pk).update(
                created_at=self.now - timedelta(days=self.rng.randint(0, 12)))
        return password

    def find_term(self):
        """The term we are in. Without one, a made-up term around today, so that
        the register and the dashboards have something to show."""
        term = Term.current()
        if term:
            return term
        last = Term.objects.filter(end_date__lt=self.today).order_by("-end_date").first()
        following = Term.objects.filter(start_date__gt=self.today).order_by("start_date").first()
        start, end = self.today - timedelta(days=70), self.today + timedelta(days=10)
        if last:
            start = max(start, last.end_date + timedelta(days=1))
        if following:
            end = min(end, following.start_date - timedelta(days=1))
        used = set(Term.objects.filter(year=self.today.year).values_list("number", flat=True))
        free = [n for n in (3, 2, 1) if n not in used]
        if not free:
            raise CommandError("First add a term that includes today in School Settings.")
        return Term.objects.create(
            school=self.school, year=self.today.year, number=free[0], start_date=start, end_date=end)

    def at(self, date, hour):
        """A moment on that day, never in the future."""
        moment = timezone.make_aware(datetime.combine(date, time(hour, self.rng.randint(0, 59))))
        return min(moment, self.now)

    def user(self, username, first, last, role):
        return User(
            username=username, first_name=first, last_name=last, role=role,
            password=self.password_hash, phone="0700000000", email=f"{username}@example.com")

    def person(self, gender=None, names=None):
        """(gender, first name, middle name, family name). Names from one community go together."""
        gender = gender or self.rng.choice("FM")
        girls, boys, families = names or self.rng.choice(content.NAMES)
        first = self.rng.choice(content.GIRLS if gender == "F" else content.BOYS)
        middle = self.rng.choice((girls if gender == "F" else boys).split())
        family = self.rng.choice([n for n in families.split() if n != middle])
        return gender, first, middle, family

    def add_staff_and_classes(self):
        def staff(username, role="teacher"):
            _, first, _, last = self.person()
            return self.user(username, first, last, role)

        taken = set(Classroom.objects.values_list("stream", flat=True))
        self.streams = next((pair for pair in STREAMS if not taken & set(pair)), None)
        if not self.streams:
            raise CommandError("All the stream names for the demo school are already used.")
        plan = [(g, s) for g in GRADES for s in self.streams]
        code = {g: f"pp{g + 2}" if g < 1 else f"g{g}" for g in GRADES}
        teachers = [staff(f"demo_{code[g]}{s.lower()}") for g, s in plan]
        specialists = {key: staff(f"demo_{key}") for key in SPECIALISTS}
        self.head = staff("demo_head", "admin")
        self.bursar = staff("demo_accounts", "bursar")
        User.objects.bulk_create([*teachers, *specialists.values(), self.head, self.bursar])

        self.classes = [
            Classroom.objects.create(
                school=self.school, grade=grade, stream=stream, class_teacher=teacher)
            for (grade, stream), teacher in zip(plan, teachers)
        ]

        def teaches(room, subject, teacher):
            SubjectTeacher.objects.create(
                classroom=room, subject=self.subjects[subject], teacher=teacher)

        for room in self.classes:
            if room.grade < 4:
                continue
            for key, subject in SPECIALISTS.items():
                if subject in self.subjects_of(room):
                    teaches(room, subject, specialists[key])
            if room.grade >= 7:
                # Class teachers who also teach a subject in the other junior classes.
                by_grade = {r.grade: r.class_teacher for r in self.classes if r.stream == room.stream}
                teaches(room, "Integrated Science", by_grade[7])
                teaches(room, "Pre-Technical Studies", by_grade[8])

    def subjects_of(self, room):
        if room.grade < 1:
            return ()
        return content.LOWER if room.grade < 4 else content.UPPER if room.grade < 7 else content.JUNIOR

    def add_families(self):
        places = [room for room in self.classes for _ in range(self.rng.randint(17, 23))]
        self.rng.shuffle(places)
        learners, parents, links, number = [], [], [], 0
        while places:
            # Brothers and sisters are usually in different classes.
            children = [places.pop() for _ in range(min(len(places), self.rng.choice((1, 1, 1, 2, 2, 3))))]
            number += 1
            names = self.rng.choice(content.NAMES)
            gender, first, _, family = self.person(names=names)
            home = [(self.user(f"demo_parent{number:03}", first, family, "parent"),
                     "mother" if gender == "F" else "father")]
            if self.rng.random() < 0.2:
                other = "M" if gender == "F" else "F"
                _, first, _, _ = self.person(other)
                home.append((self.user(f"demo_parent{number:03}b", first, family, "parent"),
                             "father" if other == "M" else "mother"))
            parents += [p for p, _ in home]
            agreed = self.now - timedelta(days=30) if self.rng.random() < 0.92 else None
            used = set()
            for room in children:
                gender, first, middle, _ = self.person(names=names)
                while first in used or middle == family:
                    gender, first, middle, _ = self.person(names=names)
                used.add(first)
                age = room.grade + 5
                learner = Learner(
                    school=self.school, first_name=first, middle_name=middle, last_name=family,
                    gender=gender, classroom=room,
                    date_of_birth=self.today - timedelta(days=age * 365 + self.rng.randint(0, 364)),
                    admitted_on=self.today - timedelta(
                        days=90 + 365 * self.rng.randint(0, max(0, room.grade)) + self.rng.randint(0, 60)))
                learners.append(learner)
                links += [Guardianship(learner=learner, parent=p, relationship=r, consent_at=agreed)
                          for p, r in home]
        # Two new learners, and a few who left.
        for learner in self.rng.sample(learners, 2):
            learner.admitted_on = max(self.today - timedelta(days=5), self.term.start_date)
        for learner in self.rng.sample([x for x in learners if x.classroom.grade > 0], 6):
            learner.status = "transferred"
        learners.sort(key=lambda x: x.admitted_on)
        for i, learner in enumerate(learners, start=1):
            learner.admission_number = f"{PREFIX}{i:04}"
        User.objects.bulk_create(parents)
        Learner.objects.bulk_create(learners)
        Guardianship.objects.bulk_create(links)
        self.learners = [x for x in learners if x.status == "active"]
        self.links = links

        pin_hash = make_password(PIN)
        agreed = {link.learner_id for link in links if link.consent_at}
        StudentPin.objects.bulk_create([
            StudentPin(learner=x, pin_hash=pin_hash)
            for x in self.learners if x.classroom.grade >= 1 and x.id in agreed])
        # What each child is like. Homework, marks and attendance all follow from this.
        self.effort = {x.id: min(0.99, max(0.35, self.rng.gauss(0.86, 0.12))) for x in self.learners}
        self.ability = {x.id: self.rng.gauss(60, 17) for x in self.learners}
        self.by_class = {room.id: [] for room in self.classes}
        for x in self.learners:
            self.by_class[x.classroom_id].append(x)

    def add_attendance(self):
        records = []
        for date in self.days:
            # Today, a few classes have not sent the register yet.
            waiting = self.rng.sample(self.classes, 3) if date == self.today else ()
            for room in self.classes:
                if room in waiting:
                    continue
                for x in self.by_class[room.id]:
                    if x.admitted_on > date:
                        continue
                    present = 0.80 + 0.17 * self.effort[x.id]
                    status = "present" if self.rng.random() < present else self.rng.choice(
                        ("absent", "absent", "late", "late", "late", "excused"))
                    note = self.rng.choice(content.NOTES[status]) if status != "present" else ""
                    records.append(AttendanceRecord(
                        learner=x, classroom=room, date=date, status=status, note=note,
                        marked_by=room.class_teacher))
        AttendanceRecord.objects.bulk_create(records, batch_size=2000)

    def add_homework(self):
        assignments, works, answers = [], [], {}
        for room in self.classes:
            subjects = self.subjects_of(room)
            if not subjects:
                continue
            bank = content.LOWER_WORK if room.grade < 4 else content.UPPER_WORK
            chosen = [(s, *work) for s in subjects for work in bank[s]]
            self.rng.shuffle(chosen)
            teachers = dict(room.subject_teachers.values_list("subject__name", "teacher"))
            past = [d for d in self.days if d < self.today]
            due_dates = sorted(self.rng.sample(past, min(8, len(past))))
            due_dates += [self.today + timedelta(days=n) for n in (2, 5)]
            for due, (subject, title, text, answer) in zip(due_dates, chosen):
                a = Assignment(
                    classroom=room, subject=self.subjects[subject], title=title, instructions=text,
                    due_date=due, max_marks=self.rng.choice((10, 10, 20)),
                    ai_helper=self.rng.random() < 0.9,
                    created_by_id=teachers.get(subject) or room.class_teacher_id)
                assignments.append(a)
                answers[id(a)] = answer
        Assignment.objects.bulk_create(assignments)
        for a in assignments:
            given = self.at(a.due_date - timedelta(days=4), 9)
            Assignment.objects.filter(pk=a.pk).update(created_at=given)
            days_old = (self.today - a.due_date).days
            for x in self.by_class[a.classroom_id]:
                if x.in_class_since > a.due_date:
                    continue
                chance = self.effort[x.id] if days_old > 0 else 0.35 * self.effort[x.id]
                if self.rng.random() > chance:
                    continue
                late = days_old > 1 and self.rng.random() < 0.06
                day = a.due_date + timedelta(days=1) if late else a.due_date - timedelta(days=self.rng.randint(0, 2))
                work = Submission(
                    assignment=a, learner=x, text=answers[id(a)], submitted_at=self.at(day, 18))
                # Teachers have marked nearly everything that is more than three days old.
                if days_old > 3 and self.rng.random() < 0.95:
                    share = min(1, max(0.2, self.rng.gauss(self.ability[x.id] + 12, 12) / 100))
                    work.score = round(a.max_marks * share)
                    words = content.PRAISE if share > 0.75 else content.OKAY if share > 0.45 else content.WEAK
                    work.feedback = self.rng.choice(words)
                    work.marked_by_id = a.created_by_id
                    work.marked_at = self.at(a.due_date + timedelta(days=2), 15)
                works.append(work)
        Submission.objects.bulk_create(works, batch_size=1000)
        self.assignments = assignments
        for x in self.learners:
            if x.classroom.grade >= 1:
                save_best(x)
        # Spread the badges out, or every parent would hear about one today.
        mine = BestStreak.objects.filter(learner__in=self.learners, badge_on__isnull=False)
        for best in mine:
            best.badge_on = self.today - timedelta(days=self.rng.randint(0, 25))
        BestStreak.objects.bulk_update(mine, ["badge_on"])

    def add_results(self):
        mid, _ = Exam.objects.get_or_create(
            term=self.term, name="Mid Term", defaults={"is_published": True})
        end, _ = Exam.objects.get_or_create(term=self.term, name="End Term")
        marks, comments = [], []
        for room in self.classes:
            subjects = self.subjects_of(room)
            if not subjects:
                continue
            teachers = dict(room.subject_teachers.values_list("subject__name", "teacher"))
            for exam in (mid, end):
                for subject in subjects:
                    if exam == end and self.rng.random() < 0.3:
                        continue  # these marks are still coming in
                    sheet, _ = MarkSheet.objects.get_or_create(
                        exam=exam, classroom=room, subject=self.subjects[subject],
                        defaults={"saved_by_id": teachers.get(subject) or room.class_teacher_id})
                    hard = self.rng.gauss(0, 5)
                    for x in self.by_class[room.id]:
                        absent = self.rng.random() < 0.02
                        score = min(sheet.out_of, max(5, round(
                            (self.ability[x.id] + hard + self.rng.gauss(0, 8)) * sheet.out_of / 100)))
                        marks.append(Mark(sheet=sheet, learner=x, score=None if absent else score))
            for x in self.by_class[room.id]:
                level = self.ability[x.id]
                comments.append(ReportComment(
                    term=self.term, learner=x,
                    teacher_comment=(
                        f"{x.first_name} works hard and helps others in class." if level > 65 else
                        f"{x.first_name} is making steady progress. More reading at home will help."
                        if level > 42 else
                        f"{x.first_name} needs extra support. Let us work together next term."),
                    head_comment="Excellent. Keep it up!" if level > 65 else "Good effort. Aim higher."))
        Mark.objects.bulk_create(marks, batch_size=2000)
        ReportComment.objects.bulk_create(comments)

    def add_fees(self):
        items = {}
        for grade in GRADES:
            tuition = 6500 if grade < 1 else 8000 if grade < 4 else 9500 if grade < 7 else 12000
            items[grade] = [
                FeeItem.objects.get_or_create(
                    term=self.term, grade=grade, name=name, defaults={"amount": amount})[0]
                for name, amount in (("Tuition", tuition), ("Lunch", 4500), ("Activities", 1000))]
        opened = self.at(self.term.start_date, 8)
        charges, payments = [], []
        for x in self.learners:
            owed = 0
            for item in items[x.classroom.grade]:
                owed += int(item.amount)
                charges.append(Charge(
                    learner=x, term=self.term, kind="fee", name=item.name, amount=item.amount,
                    item=item, created_by=self.bursar, created_at=opened))
            if self.rng.random() < 0.05:
                owed -= 4000
                charges.append(Charge(
                    learner=x, term=self.term, kind="discount", name="School bursary", amount=-4000,
                    created_by=self.bursar, created_at=opened + timedelta(minutes=5)))
            share = self.rng.choices((1, 0.7, 0.35, 0), (55, 20, 14, 11))[0]
            total = round(owed * share / 500) * 500 if share < 1 else owed
            parts = self.rng.choice((1, 2, 2, 3)) if total >= 6000 else 1
            for part in range(parts):
                amount = total // parts // 100 * 100 if part else total - (parts - 1) * (total // parts // 100 * 100)
                if amount > 0:
                    payments.append(self.payment(x, amount, x.admission_number))
        # Parents who typed a wrong admission number. The bursar has to match these.
        for typed, amount in (("DS-9999", 3500), ("GRACE G5", 5000), ("DS 12", 2000)):
            payments.append(self.payment(None, amount, typed))
        Charge.objects.bulk_create(charges, batch_size=1000)
        Payment.objects.bulk_create(payments, batch_size=1000)
        PaymentLog.objects.bulk_create([
            PaymentLog(payment=p, by=p.recorded_by, text="Demo payment") for p in payments],
            batch_size=1000)

    def payment(self, learner, amount, typed):
        method = self.rng.choices(("mpesa", "bank", "cash"), (75, 15, 10))[0] if learner else "mpesa"
        first = max(0, min(60, (self.today - self.term.start_date).days))
        days_ago = 0 if self.rng.random() < 0.02 else self.rng.randint(0, first)
        self.receipts = getattr(self, "receipts", 0) + 1
        return Payment(
            learner=learner, amount=amount, method=method,
            reference="" if method == "cash" else f"DEMO{self.receipts:06}",
            paid_at=self.at(self.today - timedelta(days=days_ago), self.rng.randint(8, 17)),
            payer="Demo payer", account_typed=typed if method == "mpesa" else "",
            is_test=method == "mpesa", recorded_by=None if method == "mpesa" else self.bursar)

    def add_helper_chats(self):
        allowed = [k for k in self.links if k.consent_at and k.learner.classroom.grade >= 4
                   and k.learner.status == "active" and self.rng.random() < 0.5]
        HelperPermission.objects.bulk_create([HelperPermission(link=k) for k in allowed])
        questions = []
        for link in self.rng.sample(allowed, min(40, len(allowed))):
            work = [a for a in self.assignments
                    if a.classroom_id == link.learner.classroom_id and a.ai_helper]
            if not work:
                continue
            a = self.rng.choice(work)
            when = self.at(min(a.due_date, self.today) - timedelta(days=1), 17)
            for i, (question, answer) in enumerate(
                    self.rng.sample(content.CHATS, self.rng.randint(1, 3))):
                questions.append(Question(
                    assignment=a, learner=link.learner, question=question, answer=answer,
                    asked_at=when + timedelta(minutes=2 * i)))
        # One worrying message, so the school can practise following it up.
        if questions:
            last = questions[-1]
            questions.append(Question(
                assignment=last.assignment, learner=last.learner, is_worrying=True,
                question="some big boys keep hitting me at break time (demo message)",
                answer=SAFE_REPLY, asked_at=self.now - timedelta(hours=2)))
        Question.objects.bulk_create(questions)

    def report(self, password):
        say = self.stdout.write
        parent = next(
            k for k in self.links
            if k.consent_at and k.learner.status == "active" and k.learner.classroom.grade == 5)
        one, two = (s.lower() for s in self.streams)
        say(self.style.SUCCESS(
            f"\nDone: {len(self.learners)} learners in {len(self.classes)} classes, for {self.term}."))
        say(f"\nPassword for every account below: {password}")
        say("Write it down. It is not shown again.\n")
        for name, what in (
            ("demo_head", "administrator"), ("demo_accounts", "bursar"),
            (f"demo_g5{one}", f"class teacher of Grade 5 {self.streams[0]} "
                              f"(also demo_pp1{one} to demo_g9{two})"),
            ("demo_maths", "subject teacher (also demo_english, demo_kiswahili, demo_science)"),
            (parent.parent.username, f"parent of {parent.learner.full_name}, Grade 5"),
        ):
            say(f"  {name:16} {what}")
        say(f"\nEvery child's PIN is {PIN}.")
        if self.is_file():
            say("To remove the demo school: python manage.py demo_school --undo")
