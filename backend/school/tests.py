from datetime import date
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import User

from .models import (
    Classroom,
    Guardianship,
    Learner,
    Notice,
    School,
    Subject,
    SubjectTeacher,
    Term,
)


class SchoolTests(APITestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role)

        self.admin = user("admin1", "admin")
        self.teacher, self.other_teacher = user("t1", "teacher"), user("t2", "teacher")
        self.bursar = user("b1", "bursar")
        self.parent, self.other_parent = user("p1", "parent"), user("p2", "parent")
        self.school = School.get()
        self.room = self.make(Classroom, grade=4, stream="East", class_teacher=self.teacher)
        self.other_room = self.make(Classroom, grade=5, class_teacher=self.other_teacher)
        self.child = self.learner("001", self.room)
        self.other_child = self.learner("002", self.other_room)
        self.link = Guardianship.objects.create(
            learner=self.child, parent=self.parent, relationship="mother")
        self.other_link = Guardianship.objects.create(
            learner=self.other_child, parent=self.other_parent, relationship="father")

    def make(self, model, **fields):
        return model.objects.create(school=self.school, **fields)

    def learner(self, number, room):
        return self.make(Learner, admission_number=number, first_name="A", last_name=number,
                         gender="F", classroom=room)

    def call(self, user, method, path, data=None):
        self.client.force_authenticate(user)
        return getattr(self.client, method)(f"/api/{path}", data, format="json")

    # Who can see what

    def test_parent_sees_only_own_child(self):
        res = self.call(self.parent, "get", "children/")
        self.assertEqual([c["admission_number"] for c in res.data], ["001"])
        self.assertEqual(self.call(self.parent, "get", f"children/{self.other_link.id}/").status_code, 404)

    def test_teacher_sees_only_own_class_and_no_private_fields(self):
        res = self.call(self.teacher, "get", "learners/")
        self.assertEqual([c["admission_number"] for c in res.data], ["001"])
        self.assertNotIn("kemis_number", res.data[0])
        self.assertNotIn("date_of_birth", res.data[0])
        self.assertEqual(self.call(self.teacher, "get", f"learners/{self.other_child.id}/").status_code, 404)

    def test_admin_pages_are_closed_to_everyone_else(self):
        for user in (self.teacher, self.bursar, self.parent):
            for path in ("users/", "classes/", "school/", "subjects/"):
                self.assertEqual(self.call(user, "get", path).status_code, 403, (user, path))
        for user in (self.bursar, self.parent):
            self.assertEqual(self.call(user, "get", "learners/").status_code, 403)

    def test_only_admin_can_write(self):
        for user in (self.teacher, self.bursar, self.parent):
            for method, path in (
                ("post", "learners/"), ("patch", f"learners/{self.child.id}/"),
                ("post", "users/"), ("post", "notices/"), ("post", "terms/"),
                ("post", "guardianships/"), ("delete", f"guardianships/{self.link.id}/"),
            ):
                self.assertEqual(self.call(user, method, path, {}).status_code, 403, (user, path))

    def test_logged_out_gets_nothing(self):
        self.client.force_authenticate(None)
        for path in ("me", "users", "learners", "children", "classes", "notices", "summary", "terms"):
            self.assertEqual(self.client.get(f"/api/{path}/").status_code, 401, path)

    def test_notices_reach_the_right_people(self):
        for audience in ("everyone", "staff", "parents"):
            self.make(Notice, title=audience, body="x", audience=audience)

        def titles(user):
            return {n["title"] for n in self.call(user, "get", "notices/").data}

        self.assertEqual(titles(self.parent), {"everyone", "parents"})
        self.assertEqual(titles(self.bursar), {"everyone", "staff"})

    # Consent

    def test_parent_gives_and_withdraws_consent_for_own_child_only(self):
        url = f"children/{self.link.id}/consent/"
        self.assertIsNotNone(self.call(self.parent, "post", url, {"agree": True}).data["consent_at"])
        self.assertIsNone(self.call(self.parent, "post", url, {"agree": False}).data["consent_at"])
        self.assertEqual(self.call(self.parent, "post", url, {}).status_code, 400)
        self.assertEqual(self.call(self.other_parent, "post", url, {"agree": True}).status_code, 404)

    def test_admin_cannot_give_consent_for_a_parent(self):
        res = self.call(self.admin, "post", "guardianships/", {
            "learner": self.child.id, "parent": self.other_parent.id,
            "relationship": "guardian", "consent_at": "2026-01-01T00:00:00Z"})
        self.assertEqual(res.status_code, 201)
        self.assertIsNone(res.data["consent_at"])

    # Admin's work

    def test_admin_adds_learner_but_not_twice(self):
        data = {"admission_number": "A9", "first_name": "N", "last_name": "M", "gender": "M"}
        self.assertEqual(self.call(self.admin, "post", "learners/", data).status_code, 201)
        res = self.call(self.admin, "post", "learners/", data | {"admission_number": "a9"})
        self.assertEqual(res.status_code, 400)

    def test_learners_cannot_be_deleted(self):
        self.assertEqual(self.call(self.admin, "delete", f"learners/{self.child.id}/").status_code, 405)

    def test_class_rules(self):
        self.assertEqual(self.call(self.admin, "post", "classes/", {"grade": 4, "stream": "east"}).status_code, 400)
        self.assertEqual(self.call(self.admin, "post", "classes/", {"grade": 5}).status_code, 400)
        self.assertEqual(self.call(self.admin, "delete", f"classes/{self.room.id}/").status_code, 400)
        res = self.call(self.admin, "post", "classes/", {"grade": 6, "class_teacher": self.parent.id})
        self.assertEqual(res.status_code, 400)

    def test_streams_of_one_grade_have_their_own_teachers(self):
        west = self.call(self.admin, "post", "classes/", {
            "grade": 4, "stream": "West", "class_teacher": self.other_teacher.id})
        self.assertEqual(west.status_code, 201)
        maths, english = Subject.objects.order_by("name").filter(name__in=("Mathematics", "English"))[::-1]
        url = f"classes/{west.data['id']}/subject-teachers/"

        def save(user, *rows):
            return self.call(user, "put", url, [{"subject": s.id, "teacher": t.id} for s, t in rows])

        res = save(self.admin, (maths, self.teacher), (english, self.other_teacher))
        self.assertEqual(
            {(x["subject_name"], x["teacher_name"]) for x in res.data["subject_teachers"]},
            {("Mathematics", "t1"), ("English", "t2")})
        self.assertEqual(len(save(self.admin, (maths, self.other_teacher)).data["subject_teachers"]), 1)
        self.assertEqual(SubjectTeacher.objects.get().teacher, self.other_teacher)
        self.assertEqual(save(self.admin, (maths, self.teacher), (maths, self.other_teacher)).status_code, 400)
        self.assertEqual(save(self.admin, (maths, self.parent)).status_code, 400)
        self.assertEqual(save(self.teacher, (maths, self.teacher)).status_code, 403)
        self.assertEqual(self.room.subject_teachers.count(), 0)  # East is not touched
        self.assertEqual(self.call(self.admin, "delete", f"subjects/{maths.id}/").status_code, 400)

    def test_subject_list(self):
        self.assertEqual(self.call(self.admin, "post", "subjects/", {"name": "French"}).status_code, 201)
        self.assertEqual(self.call(self.admin, "post", "subjects/", {"name": "french"}).status_code, 400)
        french = Subject.objects.get(name="French")
        self.assertEqual(self.call(self.teacher, "delete", f"subjects/{french.id}/").status_code, 403)
        self.assertEqual(self.call(self.admin, "delete", f"subjects/{french.id}/").status_code, 204)

    def test_same_parent_cannot_be_linked_twice(self):
        res = self.call(self.admin, "post", "guardianships/", {
            "learner": self.child.id, "parent": self.parent.id, "relationship": "mother"})
        self.assertEqual(res.status_code, 400)

    def test_term_rules(self):
        def add(number, start, end):
            return self.call(self.admin, "post", "terms/", {
                "year": 2027, "number": number, "start_date": start, "end_date": end}).status_code

        self.assertEqual(add(1, "2027-01-04", "2027-04-02"), 201)
        self.assertEqual(add(1, "2027-05-04", "2027-06-02"), 400)
        self.assertEqual(add(2, "2027-04-01", "2027-07-30"), 400)
        self.assertEqual(add(2, "2027-07-30", "2027-04-26"), 400)
        self.assertEqual(add(2, "2027-04-26", "2027-07-30"), 201)
        self.assertFalse(Term(school=self.school, start_date=date(2000, 1, 1), end_date=date(2000, 2, 1)).is_current)

    # Accounts

    def test_admin_creates_account_that_can_log_in(self):
        res = self.call(self.admin, "post", "users/", {
            "username": "new1", "first_name": "New", "last_name": "Teacher",
            "role": "teacher", "email": "n@example.com", "password": "zebra-lamp-44"})
        self.assertEqual(res.status_code, 201)
        self.assertNotIn("password", res.data)
        self.client.force_authenticate(None)
        login = self.client.post("/api/login/", {"username": "new1", "password": "zebra-lamp-44"})
        self.assertEqual(login.status_code, 200)

    def test_weak_password_is_refused(self):
        res = self.call(self.admin, "post", "users/", {
            "username": "new1", "first_name": "N", "last_name": "T", "role": "teacher",
            "email": "n@example.com", "password": "12345678"})
        self.assertIn("password", res.data)

    def test_admin_cannot_lock_self_out_or_take_over_superuser(self):
        for change in ({"role": "parent"}, {"is_active": False}):
            self.assertEqual(self.call(self.admin, "patch", f"users/{self.admin.id}/", change).status_code, 400)
        boss = User.objects.create_superuser("boss", password="a-test-pass-123", role="admin")
        res = self.call(self.admin, "patch", f"users/{boss.id}/", {"password": "zebra-lamp-44"})
        self.assertEqual(res.status_code, 400)

    def test_switched_off_account_cannot_log_in(self):
        self.call(self.admin, "patch", f"users/{self.parent.id}/", {"is_active": False})
        self.client.force_authenticate(None)
        res = self.client.post("/api/login/", {"username": "p1", "password": "a-test-pass-123"})
        self.assertEqual(res.status_code, 401)

    def test_summary_counts(self):
        admin = self.call(self.admin, "get", "summary/").data
        self.assertEqual((admin["learners"], admin["staff"], admin["classes"]), (2, 4, 2))
        self.assertEqual(self.call(self.teacher, "get", "summary/").data["learners"], 1)
        self.assertNotIn("learners", self.call(self.parent, "get", "summary/").data)

    @override_settings(DEBUG=True)
    def test_demo_school_leaves_your_own_records_alone(self):
        call_command("demo_school", stdout=StringIO())
        made_up = Learner.objects.filter(admission_number__startswith="DS-")
        self.assertGreater(made_up.count(), 300)
        self.assertEqual(self.room.learners.count(), 1)  # East is used, so it picks other names
        self.assertFalse(self.child.attendance.exists() or self.child.charges.exists())
        for user in User.objects.filter(username__in=("demo_head", "demo_g5north", "demo_accounts")):
            self.assertEqual(self.call(user, "get", "summary/").status_code, 200)
        teacher = User.objects.get(username="demo_g5north")
        self.assertGreater(self.call(teacher, "get", "summary/").data["learners"], 10)
        with self.assertRaises(CommandError):
            call_command("demo_school", stdout=StringIO())
