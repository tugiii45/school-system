from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from school.models import Classroom, Guardianship, Learner, School

from .models import AttendanceRecord


class AttendanceTests(APITestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role)

        self.admin, self.bursar = user("admin1", "admin"), user("b1", "bursar")
        self.teacher, self.other_teacher = user("t1", "teacher"), user("t2", "teacher")
        self.parent, self.other_parent = user("p1", "parent"), user("p2", "parent")
        self.school = School.get()
        self.room = Classroom.objects.create(school=self.school, grade=4, class_teacher=self.teacher)
        self.other_room = Classroom.objects.create(
            school=self.school, grade=5, class_teacher=self.other_teacher)
        self.amina, self.brian = self.learner("Amina", self.room), self.learner("Brian", self.room)
        self.zawadi = self.learner("Zawadi", self.other_room)
        Guardianship.objects.create(learner=self.amina, parent=self.parent, relationship="mother")
        Guardianship.objects.create(learner=self.zawadi, parent=self.other_parent, relationship="father")
        self.today = timezone.localdate()

    def learner(self, name, room):
        return Learner.objects.create(
            school=self.school, admission_number=name, first_name=name, last_name="X",
            gender="F", classroom=room)

    def get(self, user, path, **params):
        self.client.force_authenticate(user)
        return self.client.get(f"/api/{path}", params)

    def save(self, user, room=None, date=None, marks=None, **extra):
        self.client.force_authenticate(user)
        if marks is None:
            marks = {self.amina: "absent", self.brian: "present"}
        return self.client.post("/api/attendance/register/", {
            "classroom": (room or self.room).id, "date": str(date or self.today),
            "marks": [{"learner": who.id, "status": s, "note": "Sick"} for who, s in marks.items()],
            **extra,
        }, format="json")

    # Who can do what

    def test_teacher_marks_own_class(self):
        res = self.save(self.teacher)
        self.assertEqual(res.status_code, 200)
        self.assertEqual([x["status"] for x in res.data["learners"]], ["absent", "present"])
        self.assertEqual([x["note"] for x in res.data["learners"]], ["Sick", ""])
        self.assertEqual(res.data["saved_by"], "t1")

    def test_teacher_cannot_open_or_mark_another_class(self):
        res = self.get(self.other_teacher, "attendance/register/", classroom=self.room.id)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.save(self.other_teacher).status_code, 400)
        self.assertEqual(AttendanceRecord.objects.count(), 0)
        names = [c["name"] for c in self.get(self.teacher, "attendance/classes/").data]
        self.assertEqual(names, ["Grade 4"])

    def test_teacher_cannot_slip_in_a_learner_from_another_class(self):
        res = self.save(self.teacher, marks={
            self.amina: "present", self.brian: "present", self.zawadi: "absent"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(AttendanceRecord.objects.count(), 0)

    def test_parents_and_bursar_cannot_open_registers(self):
        for user in (self.parent, self.bursar):
            self.assertEqual(self.get(user, "attendance/classes/").status_code, 403)
            self.assertEqual(self.get(user, "attendance/register/", classroom=self.room.id).status_code, 403)
            self.assertEqual(self.save(user).status_code, 403)
        for user in (self.teacher, self.bursar, self.admin):
            self.assertEqual(self.get(user, "attendance/children/").status_code, 403)

    def test_logged_out_gets_nothing(self):
        for path in ("classes", "register", "children"):
            self.assertEqual(self.client.get(f"/api/attendance/{path}/").status_code, 401)

    # Register rules

    def test_every_learner_must_be_marked(self):
        self.assertEqual(self.save(self.teacher, marks={self.amina: "present"}).status_code, 400)

    def test_saving_again_corrects_instead_of_duplicating(self):
        self.save(self.teacher)
        self.save(self.teacher, marks={self.amina: "late", self.brian: "present"})
        self.assertEqual(AttendanceRecord.objects.count(), 2)
        self.assertEqual(self.amina.attendance.get().status, "late")

    def test_dates(self):
        self.assertEqual(self.save(self.admin, date=self.today + timedelta(days=1)).status_code, 400)
        self.assertEqual(self.save(self.teacher, date=self.today - timedelta(days=7)).status_code, 200)
        old = self.today - timedelta(days=8)
        self.assertEqual(self.save(self.teacher, date=old).status_code, 400)
        self.assertFalse(self.get(
            self.teacher, "attendance/register/", classroom=self.room.id, date=old).data["can_edit"])
        self.assertEqual(self.save(self.admin, date=old).status_code, 200)

    def test_learner_who_left_is_not_on_the_register(self):
        self.brian.status = "transferred"
        self.brian.save()
        self.assertEqual(self.save(self.teacher, marks={self.amina: "present"}).status_code, 200)

    def test_class_totals(self):
        self.save(self.teacher)
        self.save(self.teacher, date=self.today - timedelta(days=1))
        first, second = self.get(self.admin, "attendance/classes/").data
        self.assertEqual((first["learner_count"], first["present"], first["absent"]), (2, 1, 1))
        self.assertEqual((second["learner_count"], second["present"]), (1, 0))

    # Late registers, for example from a phone that was offline

    def test_late_register_never_overwrites_someone_elses(self):
        first = self.save(self.admin, base=None)
        self.assertEqual(first.status_code, 200)
        mine = {self.amina: "late", self.brian: "present"}
        res = self.save(self.teacher, marks=mine, base=None)  # thought it was unmarked
        self.assertEqual(res.status_code, 409)
        self.assertEqual(self.amina.attendance.get().status, "absent")
        # After looking at the saved one, the teacher may choose to replace it.
        self.assertEqual(self.save(self.teacher, marks=mine, base=first.data["saved_at"]).status_code, 200)
        self.assertEqual(self.amina.attendance.get().status, "late")
        self.assertEqual(self.save(self.teacher, base=first.data["saved_at"]).status_code, 409)

    def test_the_same_register_sent_twice_is_fine(self):
        first = self.save(self.teacher, base=None).data
        again = self.save(self.teacher, base=None)
        self.assertEqual((again.status_code, again.data["saved_at"]), (200, first["saved_at"]))
        self.assertEqual(AttendanceRecord.objects.count(), 2)

    def test_base_survives_the_trip_to_the_browser(self):
        self.save(self.teacher, base=None)
        seen = self.get(self.teacher, "attendance/register/", classroom=self.room.id).json()["saved_at"]
        res = self.save(self.teacher, marks={self.amina: "late", self.brian: "late"}, base=seen)
        self.assertEqual(res.status_code, 200)

    # Parents

    def test_parent_sees_only_own_child(self):
        self.save(self.teacher)
        self.save(self.other_teacher, room=self.other_room, marks={self.zawadi: "present"})
        res = self.get(self.parent, "attendance/children/")
        self.assertEqual([(c["name"], c["percent"]) for c in res.data], [("Amina X", 0)])
        self.assertEqual(len(res.data[0]["days"]), 1)

    def test_absence_alert_reaches_only_that_parent_and_then_ends(self):
        self.save(self.teacher)
        self.save(self.teacher, date=self.today - timedelta(days=3))
        alerts = self.get(self.parent, "summary/").data["absences"]
        self.assertEqual([(a["name"], a["date"]) for a in alerts], [("Amina X", self.today)])
        self.assertEqual(self.get(self.other_parent, "summary/").data["absences"], [])

    def test_alert_goes_away_when_corrected(self):
        self.save(self.teacher)
        self.save(self.teacher, marks={self.amina: "present", self.brian: "present"})
        self.assertEqual(self.get(self.parent, "summary/").data["absences"], [])

    # Dashboard

    def test_dashboard_figures(self):
        before = self.get(self.teacher, "summary/").data["attendance"]
        self.assertEqual(before, {"value": "–", "note": "Not marked yet"})
        self.save(self.teacher, marks={self.amina: "late", self.brian: "absent"})
        self.assertEqual(self.get(self.teacher, "summary/").data["attendance"], {"value": "1", "note": "1 away"})
        self.assertEqual(self.get(self.admin, "summary/").data["attendance"], {"value": "50%", "note": "1 of 2 classes in"})
        self.assertEqual(self.get(self.parent, "summary/").data["attendance"], {"value": "100%", "note": "Last 90 days"})
        self.assertNotIn("attendance", self.get(self.bursar, "summary/").data)
