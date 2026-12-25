from datetime import time
from io import StringIO

from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from accounts.models import User
from school.models import Classroom, Guardianship, Learner, School, Subject, SubjectTeacher
from students.authentication import StudentToken

from .management.demo import fill_demo_timetable
from .models import Lesson, Period
from .week import Teachers, clashes


class TimetableTests(APITestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(
                name, password="a-test-pass-123", role=role, first_name=name.title(), last_name="X")

        self.admin, self.bursar = user("boss", "admin"), user("money", "bursar")
        self.east_teacher, self.west_teacher, self.maths_teacher = (
            user(n, "teacher") for n in ("east", "west", "maths"))
        self.mother, self.stranger = user("mum", "parent"), user("other", "parent")
        self.school = School.get()
        self.maths, self.english = (
            Subject.objects.get_or_create(school=self.school, name=n)[0] for n in ("Mathematics", "English"))
        self.east = Classroom.objects.create(
            school=self.school, grade=4, stream="East", class_teacher=self.east_teacher)
        self.west = Classroom.objects.create(
            school=self.school, grade=4, stream="West", class_teacher=self.west_teacher)
        for room in (self.east, self.west):
            SubjectTeacher.objects.create(classroom=room, subject=self.maths, teacher=self.maths_teacher)
        self.one = Period.objects.create(school=self.school, name="Lesson 1", start=time(8), end=time(8, 40))
        self.rest = Period.objects.create(
            school=self.school, name="Break", start=time(8, 40), end=time(9), is_break=True)
        self.two = Period.objects.create(school=self.school, name="Lesson 2", start=time(9), end=time(9, 40))
        self.amina = Learner.objects.create(
            school=self.school, admission_number="A1", first_name="Amina", last_name="H", gender="F",
            classroom=self.east)
        self.link = Guardianship.objects.create(
            learner=self.amina, parent=self.mother, relationship="mother", consent_at=timezone.now())

    def call(self, user, method, path, data=None):
        self.client.force_authenticate(user)
        return getattr(self.client, method)(f"/api/timetable/{path}", data, format="json")

    def lesson(self, day=1, period=None, subject=None, title=""):
        return {"day": day, "period": (period or self.one).id,
                "subject": subject.id if subject else None, "title": title}

    def save(self, room, *lessons, user=None, **more):
        return self.call(user or self.admin, "put", f"classes/{room.id}/", {"lessons": lessons, **more})

    # --- saving a class

    def test_save_replaces_the_week(self):
        self.assertEqual(self.save(self.east, self.lesson(subject=self.maths),
                                   self.lesson(2, title="Games")).status_code, 200)
        done = self.save(self.east, self.lesson(3, subject=self.english))
        self.assertEqual([x["day"] for x in done.data["lessons"]], [3])

    def test_wrong_lessons_are_refused_and_nothing_is_lost(self):
        self.save(self.east, self.lesson(subject=self.maths))
        for bad in (
            [self.lesson(period=self.rest, title="x")], [self.lesson(6, title="x")], [self.lesson()],
            [self.lesson(subject=self.maths, title="both")],
            [self.lesson(title="a"), self.lesson(title="b")],
        ):
            self.assertEqual(self.save(self.east, *bad).status_code, 400)
        self.assertEqual(self.east.lessons.count(), 1)

    def test_a_teacher_in_two_places_is_refused_until_allowed(self):
        self.save(self.east, self.lesson(subject=self.maths))
        no = self.save(self.west, self.lesson(subject=self.maths))
        self.assertEqual(no.status_code, 409)
        self.assertEqual(no.data["detail"], "Maths X is already with Grade 4 East on Monday, Lesson 1.")
        self.assertEqual(self.west.lessons.count(), 0)
        self.assertEqual(self.save(self.west, self.lesson(subject=self.maths), allow_clashes=True).status_code, 200)
        overview = self.call(self.admin, "get", "").data
        self.assertEqual(len(overview["clashes"]), 1)
        self.assertEqual(overview["clashes"][0]["teacher"], "Maths X")

    def test_no_clash_for_other_times_teachers_and_titles(self):
        self.save(self.east, self.lesson(subject=self.maths), self.lesson(2, title="Assembly"),
                  self.lesson(3, subject=self.english))
        self.assertEqual(self.save(
            self.west, self.lesson(period=self.two, subject=self.maths), self.lesson(2, title="Assembly"),
            self.lesson(3, subject=self.english)).status_code, 200)

    def test_saving_the_same_class_again_does_not_clash_with_itself(self):
        for _ in range(2):
            self.assertEqual(self.save(self.east, self.lesson(subject=self.maths)).status_code, 200)

    def test_page_knows_who_is_busy(self):
        self.save(self.east, self.lesson(subject=self.maths))
        data = self.call(self.admin, "get", f"classes/{self.west.id}/").data
        self.assertEqual(data["busy"], {self.maths_teacher.id: {f"1-{self.one.id}": "Grade 4 East"}})
        who = {s["name"]: s["teacher_name"] for s in data["subjects"]}
        self.assertEqual((who["Mathematics"], who["English"]), ("Maths X", "West X"))

    def test_changing_the_teacher_changes_the_timetable(self):
        self.save(self.east, self.lesson(subject=self.maths))
        SubjectTeacher.objects.filter(classroom=self.east).update(teacher=self.west_teacher)
        self.assertEqual(len(self.call(self.west_teacher, "get", "mine/").data["mine"]["lessons"]), 1)
        self.assertEqual(self.call(self.maths_teacher, "get", "mine/").data["mine"]["lessons"], [])

    def test_overview(self):
        self.save(self.east, self.lesson(subject=self.english))
        Classroom.objects.filter(pk=self.east.pk).update(class_teacher=None)
        data = self.call(self.admin, "get", "").data
        self.assertEqual(data["places"], 10)
        self.assertEqual({c["name"]: c["lessons"] for c in data["classes"]}["Grade 4 East"], 1)
        self.assertEqual(data["no_teacher"], ["Grade 4 East: English"])

    # --- lesson times

    def test_times(self):
        def add(name, start, end, **more):
            return self.call(self.admin, "post", "periods/", {"name": name, "start": start, "end": end, **more})
        self.assertEqual(add("Lesson 3", "09:40", "10:20").status_code, 201)
        for start, end in (("09:30", "10:00"), ("07:00", "12:00"), ("11:00", "11:00"), ("12:00", "11:00")):
            self.assertEqual(add("Bad", start, end).status_code, 400)
        moved = self.call(self.admin, "patch", f"periods/{self.one.id}/", {"start": "07:50"})
        self.assertEqual(moved.status_code, 200)

    def test_a_time_with_lessons(self):
        self.save(self.east, self.lesson(subject=self.maths))
        url = f"periods/{self.one.id}/"
        self.assertEqual(self.call(self.admin, "patch", url, {"is_break": True}).status_code, 400)
        self.assertEqual(self.call(self.admin, "get", "periods/").data[0]["lesson_count"], 1)
        self.assertEqual(self.call(self.admin, "delete", url).status_code, 204)
        self.assertEqual(Lesson.objects.count(), 0)

    def test_example_day_only_when_empty(self):
        self.assertEqual(self.call(self.admin, "post", "periods/example/").status_code, 400)
        Period.objects.all().delete()
        self.assertEqual(self.call(self.admin, "post", "periods/example/").status_code, 201)
        self.assertEqual(Period.objects.filter(is_break=False).count(), 8)

    # --- who sees what

    def test_only_the_administrator_changes_anything(self):
        for user in (self.east_teacher, self.mother, self.bursar):
            self.assertEqual(self.save(self.east, user=user).status_code, 403)
            for path in ("", "periods/", f"classes/{self.east.id}/", f"teachers/{self.maths_teacher.id}/", "pdf/"):
                self.assertEqual(self.call(user, "get", path).status_code, 403)

    def test_teacher_sees_own_lessons_and_own_class(self):
        self.save(self.east, self.lesson(subject=self.maths), self.lesson(2, subject=self.english))
        data = self.call(self.maths_teacher, "get", "mine/").data
        self.assertEqual([(x["name"], x["note"]) for x in data["mine"]["lessons"]], [("Mathematics", "Grade 4 East")])
        self.assertEqual(data["classes"], [])
        data = self.call(self.east_teacher, "get", "mine/").data
        self.assertEqual([x["name"] for x in data["mine"]["lessons"]], ["English"])
        self.assertEqual(len(data["classes"][0]["week"]["lessons"]), 2)

    def test_parent_and_child_see_the_childs_class(self):
        self.save(self.east, self.lesson(subject=self.maths))
        data = self.call(self.mother, "get", "children/").data
        self.assertEqual(data[0]["week"]["lessons"][0]["note"], "Maths X")
        self.assertEqual(self.call(self.stranger, "get", "children/").data, [])
        child = APIClient()
        child.credentials(HTTP_AUTHORIZATION=f"Bearer {StudentToken.for_link(self.link)}")
        self.assertEqual(len(child.get("/api/student/timetable/").data["lessons"]), 1)
        self.assertEqual(child.get("/api/timetable/children/").status_code, 401)

    def test_pdfs(self):
        self.save(self.east, self.lesson(subject=self.maths))
        for user, path, wanted in (
            (self.admin, "pdf/", 200), (self.admin, f"classes/{self.west.id}/pdf/", 200),
            (self.admin, f"teachers/{self.maths_teacher.id}/pdf/", 200), (self.maths_teacher, "mine/pdf/", 200),
            (self.east_teacher, f"classes/{self.east.id}/pdf/", 200),
            (self.east_teacher, f"classes/{self.west.id}/pdf/", 404),
            (self.mother, f"classes/{self.east.id}/pdf/", 200), (self.mother, f"classes/{self.west.id}/pdf/", 404),
            (self.stranger, f"classes/{self.east.id}/pdf/", 404), (self.bursar, "pdf/", 403),
            (self.mother, f"teachers/{self.maths_teacher.id}/pdf/", 403),
        ):
            res = self.call(user, "get", path)
            self.assertEqual(res.status_code, wanted, path)
            if wanted == 200:
                self.assertTrue(res.content.startswith(b"%PDF"))
        Period.objects.all().delete()
        self.assertEqual(self.call(self.maths_teacher, "get", "mine/pdf/").status_code, 404)

    def test_a_used_subject_cant_be_deleted(self):
        art = Subject.objects.create(school=self.school, name="Pottery")
        self.save(self.east, self.lesson(subject=art))
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"/api/subjects/{art.id}/").status_code, 400)

    def test_more_lessons_need_no_more_queries(self):
        def count():
            with CaptureQueriesContext(connection, ) as found:
                self.call(self.admin, "get", "")
            return len(found)
        self.save(self.east, self.lesson(subject=self.maths))
        before = count()
        self.save(self.west, *(self.lesson(d, self.two, self.english) for d in range(1, 6)))
        self.assertEqual(count(), before)

    @override_settings(DEBUG=True)
    def test_demo(self):
        for name in ("Kiswahili", "Religious Education", "Creative Arts", "Science and Technology",
                     "Social Studies", "Agriculture"):
            Subject.objects.get_or_create(school=self.school, name=name)
        self.save(self.west, self.lesson(subject=self.maths))
        self.assertEqual(fill_demo_timetable("A"), 1)  # only East has a demo learner
        self.assertEqual(self.east.lessons.count(), 10)
        self.assertEqual(self.west.lessons.count(), 1)
        self.assertEqual(clashes(Teachers()), [])
        with self.assertRaisesMessage(Exception, "no demo classes"):
            call_command("demo_timetable", stdout=StringIO())
