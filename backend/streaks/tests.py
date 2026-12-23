from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from assignments.models import Assignment, Submission
from attendance.models import AttendanceRecord
from school.models import Classroom, Guardianship, Learner, School, Subject, Term

from .models import BestStreak
from .rules import save_best, streak_for


class StreakTests(APITestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role)

        self.teacher, self.other_teacher = user("t1", "teacher"), user("t2", "teacher")
        self.parent = user("p1", "parent")
        self.school, self.today = School.get(), timezone.localdate()
        self.subject = Subject.objects.first()
        self.room = Classroom.objects.create(school=self.school, grade=4, class_teacher=self.teacher)
        self.child = self.learner("Amina")
        Guardianship.objects.create(learner=self.child, parent=self.parent, relationship="mother")
        self.day = 100  # homework() works forward from 100 days ago

    def learner(self, name):
        return Learner.objects.create(
            school=self.school, admission_number=name, first_name=name, last_name="X",
            gender="F", classroom=self.room, admitted_on=self.today - timedelta(days=300))

    def homework(self, pattern, room=None):
        """o = on time, l = late, x = missing. Each is due one day after the last."""
        made = []
        for letter in pattern:
            due = self.today - timedelta(days=self.day)
            self.day -= 1
            work = Assignment.objects.create(
                classroom=room or self.room, subject=self.subject, title=f"Due {due}",
                instructions="x", due_date=due)
            if letter != "x":
                late = timedelta(days=1 if letter == "l" else 0)
                noon = timezone.make_aware(timezone.datetime(due.year, due.month, due.day, 12))
                Submission.objects.create(
                    assignment=work, learner=self.child, text="x", submitted_at=noon + late)
            made.append(work)
        return made

    def streak(self):
        return streak_for(Learner.objects.get(pk=self.child.pk))

    def check(self, current, best, freezes):
        s = self.streak()
        self.assertEqual((s["current"], s["best"], s["freezes_left"]), (current, best, freezes))

    def whole_year_is_one_term(self):
        return Term.objects.create(
            school=self.school, year=self.today.year, number=1,
            start_date=self.today - timedelta(days=200), end_date=self.today + timedelta(days=30))

    # The rules

    def test_on_time_grows_and_starts_at_zero(self):
        self.check(0, 0, 2)
        self.homework("ooo")
        self.check(3, 3, 2)

    def test_two_freezes_then_reset(self):
        self.whole_year_is_one_term()
        self.homework("ooox")
        self.check(3, 3, 1)
        self.homework("ol")
        self.check(4, 4, 0)
        self.homework("x")
        self.check(0, 4, 0)
        self.homework("oo")
        self.check(2, 4, 0)
        self.assertEqual(
            [h["result"] for h in self.streak()["history"]][:5],
            ["on_time", "on_time", "missed", "freeze", "on_time"])

    def test_no_freeze_is_wasted_when_there_is_no_streak(self):
        self.whole_year_is_one_term()
        self.homework("xxxo")
        self.check(1, 1, 2)

    def test_new_term_brings_new_freezes(self):
        def term(number, start, end):
            Term.objects.create(school=self.school, year=2020, number=number,
                                start_date=self.today - timedelta(days=start),
                                end_date=self.today - timedelta(days=end))

        term(1, 100, 97)
        term(2, 96, 0)
        self.homework("ooxx")  # both freezes of the first term
        self.homework("xx")  # both freezes of the second term
        self.check(2, 2, 0)
        self.homework("x")
        self.check(0, 2, 0)

    def test_work_that_is_not_due_yet_does_not_hurt(self):
        self.homework("oo")
        Assignment.objects.create(
            classroom=self.room, subject=self.subject, title="Today", instructions="x",
            due_date=self.today)
        self.check(2, 2, 2)

    def test_early_work_counts_at_once(self):
        self.homework("oo")
        work = Assignment.objects.create(
            classroom=self.room, subject=self.subject, title="Next week", instructions="x",
            due_date=self.today + timedelta(days=7))
        Submission.objects.create(
            assignment=work, learner=self.child, text="x", submitted_at=timezone.now())
        self.check(3, 3, 2)

    def test_excused_in_the_register_does_not_hurt_but_absent_does(self):
        self.whole_year_is_one_term()
        _, _, first, second = self.homework("ooxx")
        for work, status in ((first, "excused"), (second, "absent")):
            AttendanceRecord.objects.create(
                learner=self.child, classroom=self.room, date=work.due_date, status=status)
        self.check(2, 2, 1)

    # Teacher excuses

    def excuse(self, user, work, excused=True, learner=None):
        self.client.force_authenticate(user)
        return self.client.post(
            f"/api/assignments/{work.id}/excuse/",
            {"learner": (learner or self.child).id, "excused": excused}, format="json").status_code

    def test_teacher_excuse_repairs_the_streak(self):
        self.whole_year_is_one_term()
        *_, missed = self.homework("oooxxx")
        self.check(0, 3, 0)
        self.assertEqual(self.excuse(self.teacher, missed), 200)
        self.check(3, 3, 0)
        self.assertEqual(self.excuse(self.teacher, missed, excused=False), 200)
        self.check(0, 3, 0)

    def test_only_the_right_teacher_and_class(self):
        work = self.homework("x")[0]
        self.assertEqual(self.excuse(self.other_teacher, work), 404)
        self.assertEqual(self.excuse(self.parent, work), 403)
        room = Classroom.objects.create(school=self.school, grade=5)
        stranger = self.learner("Zed")
        stranger.classroom = room
        stranger.save()
        self.assertEqual(self.excuse(self.teacher, work, learner=stranger), 404)

    def test_excused_work_is_not_overdue(self):
        work = self.homework("x")[0]
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get("/api/summary/").data["due"]["note"], "1 overdue")
        self.excuse(self.teacher, work)
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get("/api/summary/").data["due"]["note"], "Nothing overdue")
        data = self.client.get("/api/assignments/children/").data[0]
        self.assertTrue(data["assignments"][0]["is_excused"])

    # Moving class, best streak and badges

    def test_new_class_starts_fresh_and_keeps_badges(self):
        new_room = Classroom.objects.create(school=self.school, grade=5)
        self.homework("xxx", room=new_room)  # last year's homework of that class
        self.homework("ooooo")
        save_best(self.child)
        self.child.classroom = new_room
        self.child.save()
        self.check(0, 5, 2)
        s = self.streak()
        self.assertEqual((s["badges"], s["next_badge"]), ([3, 5], 10))
        self.assertEqual(Assignment.for_learner(self.child).count(), 0)

    def test_saving_a_learner_without_moving_changes_nothing(self):
        self.child.first_name = "Aminah"
        self.child.save()
        self.assertIsNone(self.child.class_since)

    def test_parent_hears_about_a_new_badge_for_a_week(self):
        def news(user):
            self.client.force_authenticate(user)
            return [(b["name"], b["badge"]) for b in self.client.get("/api/summary/").data["badges"]]

        self.homework("oo")
        save_best(self.child)
        self.assertEqual(news(self.parent), [])
        self.homework("o")
        save_best(self.child)
        self.assertEqual(news(self.parent), [("Amina", 3)])
        self.assertEqual(news(User.objects.create_user("p2", role="parent")), [])
        BestStreak.objects.update(badge_on=self.today - timedelta(days=7))
        self.assertEqual(news(self.parent), [])
        self.homework("o")  # 4 in a row is not a badge, so it is not news again
        save_best(self.child)
        self.assertEqual(news(self.parent), [])

    # Who sees it

    def test_dashboard_and_class_page(self):
        self.homework("ooo")
        self.learner("Brian")
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get("/api/summary/").data["streak"]["value"], "1")
        rows = self.client.get("/api/streaks/class/").data
        self.assertEqual(sorted(r["current"] for r in rows), [0, 3])
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get("/api/streaks/class/").data, [])
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get("/api/streaks/class/").status_code, 403)
        self.assertEqual(self.client.get("/api/summary/").data["streak"]["value"], "3")
        self.assertEqual(self.client.get("/api/student/streak/").status_code, 403)

    def test_a_whole_class_is_read_in_few_queries(self):
        self.homework("oxo")
        for i in range(20):
            self.learner(f"L{i}")
        self.client.force_authenticate(self.teacher)
        with self.assertNumQueries(7):
            self.client.get("/api/streaks/class/")
