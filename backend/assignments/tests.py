import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from accounts.models import User
from school.models import Classroom, Guardianship, Learner, School, Subject, SubjectTeacher
from students.models import StudentPin

from .models import Assignment, Submission


def pdf(content=b"%PDF-1.4 my work"):
    return SimpleUploadedFile("work.pdf", content, content_type="application/pdf")


class AssignmentTests(APITestCase):
    def setUp(self):
        # Test files go to a temporary folder, never to the real media folder.
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        settings = override_settings(MEDIA_ROOT=folder)
        settings.enable()
        self.addCleanup(settings.disable)

        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role)

        self.admin, self.bursar = user("admin1", "admin"), user("b1", "bursar")
        self.teacher, self.other_teacher = user("t1", "teacher"), user("t2", "teacher")
        self.parent, self.other_parent = user("p1", "parent"), user("p2", "parent")
        school = School.get()
        self.today = timezone.localdate()
        self.maths, self.english = (
            Subject.objects.get_or_create(school=school, name=n)[0] for n in ("Mathematics", "English"))

        def family(name, grade, teacher, parent):
            room = Classroom.objects.create(school=school, grade=grade, class_teacher=teacher)
            learner = Learner.objects.create(
                school=school, admission_number=name, first_name=name, last_name="X", gender="F",
                classroom=room, admitted_on=self.today - timedelta(days=100))
            link = Guardianship.objects.create(
                learner=learner, parent=parent, relationship="mother", consent_at=timezone.now())
            StudentPin.choose(learner, "2468")
            return room, learner, link

        self.room, self.amina, self.link = family("Amina", 4, self.teacher, self.parent)
        self.other_room, self.zawadi, self.other_link = family(
            "Zawadi", 5, self.other_teacher, self.other_parent)
        self.work = self.assignment(self.room)

    def assignment(self, room, days=2, **extra):
        return Assignment.objects.create(**{
            "classroom": room, "subject": self.maths, "title": "Fractions", "instructions": "Do 1 to 5",
            "due_date": self.today + timedelta(days=days), "max_marks": 10, **extra})

    def as_user(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def enter(self, parent=None, link=None, pin="2468"):
        return self.as_user(parent or self.parent).post(
            f"/api/student/children/{(link or self.link).id}/enter/", {"pin": pin})

    def as_student(self, parent=None, link=None):
        client = APIClient()
        token = self.enter(parent, link).data["token"]
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client

    def submit(self, client=None, work=None, **data):
        return (client or self.as_student()).post(
            f"/api/student/assignments/{(work or self.work).id}/submit/",
            data or {"text": "My answer"}, format="multipart")

    # The PIN and the student token

    def test_pin_rules(self):
        self.assertEqual(self.enter(pin="1111").status_code, 400)
        self.assertEqual(self.enter(link=self.other_link).status_code, 404)
        client = self.as_user(self.parent)
        url = f"/api/student/children/{self.link.id}/pin/"
        for bad in ("123", "12345", "abcd", ""):
            self.assertEqual(client.post(url, {"pin": bad}).status_code, 400, bad)
        self.assertEqual(client.post(url, {"pin": "1357"}).status_code, 200)
        self.assertEqual(self.enter(pin="1357").status_code, 200)
        self.assertNotIn("1357", StudentPin.objects.get(learner=self.amina).pin_hash[:20])
        other = f"/api/student/children/{self.other_link.id}/pin/"
        self.assertEqual(client.post(other, {"pin": "1357"}).status_code, 404)

    def test_five_wrong_pins_lock_the_right_one_too(self):
        for _ in range(5):
            self.enter(pin="0000")
        self.assertEqual(self.enter().status_code, 400)
        StudentPin.objects.update(locked_until=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.enter().status_code, 200)

    def test_student_token_opens_nothing_else(self):
        client = self.as_student()
        self.assertEqual(client.get("/api/student/me/").data["first_name"], "Amina")
        for path in ("me", "summary", "children", "notices", "terms", "assignments/children",
                     "attendance/children", "assignments"):
            self.assertEqual(client.get(f"/api/{path}/").status_code, 401, path)
        self.assertEqual(
            client.post(f"/api/student/children/{self.link.id}/pin/", {"pin": "1111"}).status_code, 401)

    def test_normal_login_does_not_open_student_pages(self):
        login = self.client.post("/api/login/", {"username": "p1", "password": "a-test-pass-123"})
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        self.assertEqual(self.client.get("/api/student/me/").status_code, 401)

    def test_consent_is_needed_and_withdrawing_it_closes_the_view(self):
        client = self.as_student()
        Guardianship.objects.filter(id=self.link.id).update(consent_at=None)
        self.assertEqual(client.get("/api/student/me/").status_code, 401)
        self.assertEqual(self.enter().status_code, 400)

    def test_view_closes_when_learner_leaves(self):
        client = self.as_student()
        Learner.objects.filter(id=self.amina.id).update(status="transferred")
        self.assertEqual(client.get("/api/student/assignments/").status_code, 401)

    # Handing in

    def test_child_sees_only_own_class_work(self):
        self.assignment(self.other_room, title="Secret")
        titles = [a["title"] for a in self.as_student().get("/api/student/assignments/").data]
        self.assertEqual(titles, ["Fractions"])

    def test_work_due_before_joining_is_hidden(self):
        self.assignment(self.room, days=-200, title="Old")
        self.assertEqual(len(self.as_student().get("/api/student/assignments/").data), 1)

    def test_typed_scanned_or_both(self):
        res = self.submit(text="Half")
        self.assertEqual((res.status_code, res.data["text"], res.data["has_pdf"]), (200, "Half", False))
        res = self.submit(text="Half", pdf=pdf())
        self.assertTrue(res.data["has_pdf"])
        self.assertEqual(self.submit(text="  ", remove_pdf="true").status_code, 400)
        self.assertEqual(Submission.objects.count(), 1)

    def test_handing_in_grows_the_streak(self):
        client = self.as_student()
        self.assertEqual(client.get("/api/student/streak/").data["current"], 0)
        self.submit(client)
        self.assertEqual(client.get("/api/student/streak/").data["current"], 1)
        self.submit(client)  # changing the work doesn't count twice
        self.assertEqual(client.get("/api/student/streak/").data["current"], 1)
        self.assertEqual(self.amina.best_streak.length, 1)

    def test_bad_files_are_refused(self):
        self.assertEqual(self.submit(pdf=pdf(b"<html>not a pdf")).status_code, 400)
        self.assertEqual(self.submit(pdf=pdf(b"%PDF-" + b"x" * (10 * 1024 * 1024))).status_code, 400)
        self.assertEqual(Submission.objects.count(), 0)

    def test_cannot_hand_in_for_another_class(self):
        self.assertEqual(self.submit(work=self.assignment(self.other_room)).status_code, 404)

    def test_replacing_keeps_or_swaps_the_file(self):
        self.submit(pdf=pdf(b"%PDF-one"))
        first = Path(Submission.objects.get().pdf.path)
        self.submit(text="More")
        self.assertEqual(Path(Submission.objects.get().pdf.path), first)
        with self.captureOnCommitCallbacks(execute=True):
            self.submit(pdf=pdf(b"%PDF-two"))
        self.assertFalse(first.exists())
        self.assertEqual(Path(Submission.objects.get().pdf.path).read_bytes(), b"%PDF-two")

    def test_late_work_is_accepted_once(self):
        late = self.assignment(self.room, days=-1)
        res = self.submit(work=late)
        self.assertEqual((res.status_code, res.data["is_late"]), (200, True))
        self.assertEqual(self.submit(work=late).status_code, 400)

    def test_on_time_until_midnight_in_kenya(self):
        zone, day = timezone.get_current_timezone(), self.work.due_date

        def late(when):
            return Submission(assignment=self.work, learner=self.amina, submitted_at=when).is_late

        self.assertFalse(late(datetime(day.year, day.month, day.day, 23, 59, tzinfo=zone)))
        after = datetime(day.year, day.month, day.day, 0, 1, tzinfo=zone) + timedelta(days=1)
        self.assertTrue(late(after))

    # The teacher

    def test_teacher_sets_work_for_own_class_only(self):
        def create(room, **extra):
            return self.as_user(self.teacher).post("/api/assignments/", {
                "classroom": room.id, "subject": self.english.id, "title": "Essay",
                "instructions": "Write", "due_date": str(self.today), **extra}, format="json")

        self.assertEqual(create(self.room).status_code, 201)
        self.assertEqual(create(self.other_room).status_code, 400)
        self.assertEqual(create(self.room, due_date=str(self.today - timedelta(days=1))).status_code, 400)
        self.assertEqual(create(self.room, max_marks=0).status_code, 400)

    def test_only_teachers_manage_assignments(self):
        for user in (self.admin, self.bursar, self.parent):
            self.assertEqual(self.as_user(user).get("/api/assignments/").status_code, 403)
            self.assertEqual(self.as_user(user).post("/api/assignments/", {}).status_code, 403)
        self.assertEqual(
            self.as_user(self.other_teacher).get(f"/api/assignments/{self.work.id}/").status_code, 404)

    def test_marking(self):
        sid = self.submit().data["id"]
        url = f"/api/assignments/submissions/{sid}/mark/"
        teacher = self.as_user(self.teacher)
        self.assertEqual(teacher.post(url, {"score": 11}).status_code, 400)
        self.assertEqual(teacher.post(url, {"feedback": "Good"}).status_code, 400)
        self.assertEqual(self.as_user(self.other_teacher).post(url, {"score": 5}).status_code, 404)
        self.assertEqual(self.as_user(self.parent).post(url, {"score": 5}).status_code, 403)
        self.assertEqual(teacher.post(url, {"score": 8, "feedback": "Good"}).status_code, 200)
        self.assertEqual(self.submit().status_code, 400)  # no changes after marking
        mine = self.as_student().get("/api/student/assignments/").data[0]["submission"]
        self.assertEqual((mine["score"], mine["feedback"]), (8, "Good"))
        res = teacher.patch(f"/api/assignments/{self.work.id}/", {"max_marks": 5}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_comment_only_assignment(self):
        work = self.assignment(self.room, max_marks=None)
        sid = self.submit(work=work).data["id"]
        url, teacher = f"/api/assignments/submissions/{sid}/mark/", self.as_user(self.teacher)
        self.assertEqual(teacher.post(url, {}).status_code, 400)
        self.assertEqual(teacher.post(url, {"feedback": "Lovely"}).status_code, 200)

    def test_class_list_shows_who_has_not_handed_in(self):
        teacher, url = self.as_user(self.teacher), f"/api/assignments/{self.work.id}/submissions/"
        self.assertIsNone(teacher.get(url).data[0]["submission"])
        self.submit()
        self.assertEqual(teacher.get(url).data[0]["submission"]["text"], "My answer")
        self.assertEqual(teacher.delete(f"/api/assignments/{self.work.id}/").status_code, 400)
        self.assertEqual(self.as_user(self.other_teacher).get(url).status_code, 404)

    # Subject teachers

    def teach(self, teacher, room, subject):
        return SubjectTeacher.objects.create(classroom=room, teacher=teacher, subject=subject)

    def create(self, teacher, room, subject):
        return self.as_user(teacher).post("/api/assignments/", {
            "classroom": room.id, "subject": subject.id, "title": "T", "instructions": "I",
            "due_date": str(self.today)}, format="json").status_code

    def test_subject_teacher_handles_only_own_subject_in_that_class(self):
        # Zawadi's class teacher also teaches Maths to Amina's class.
        self.teach(self.other_teacher, self.room, self.maths)
        english = self.assignment(self.room, subject=self.english)
        client = self.as_user(self.other_teacher)
        self.assertEqual([a["id"] for a in client.get("/api/assignments/").data], [self.work.id])
        self.assertEqual(client.get(f"/api/assignments/{english.id}/submissions/").status_code, 404)
        self.assertEqual(self.create(self.other_teacher, self.room, self.maths), 201)
        self.assertEqual(self.create(self.other_teacher, self.room, self.english), 400)
        # In their own class they may set any subject.
        self.assertEqual(self.create(self.other_teacher, self.other_room, self.english), 201)

        maths_id = self.submit(pdf=pdf()).data["id"]
        english_id = self.submit(work=english, pdf=pdf()).data["id"]
        for sid, code in ((maths_id, 200), (english_id, 404)):
            res = client.get(f"/api/assignments/submissions/{sid}/pdf/")
            self.assertEqual(res.status_code, code)
            res.close()
            mark = client.post(f"/api/assignments/submissions/{sid}/mark/", {"score": 5})
            self.assertEqual(mark.status_code, code)
        # The class teacher still sees both subjects.
        self.assertEqual(len(self.as_user(self.teacher).get("/api/assignments/").data), 3)

    def test_subject_teacher_cannot_switch_work_to_another_subject(self):
        self.teach(self.other_teacher, self.room, self.maths)
        res = self.as_user(self.other_teacher).patch(
            f"/api/assignments/{self.work.id}/", {"subject": self.english.id}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_being_subject_teacher_gives_no_attendance_or_contacts(self):
        maths_only = User.objects.create_user("t3", password="a-test-pass-123", role="teacher")
        self.teach(maths_only, self.room, self.maths)
        client = self.as_user(maths_only)
        self.assertFalse(client.get("/api/me/").data["is_class_teacher"])
        self.assertEqual(client.get("/api/learners/").data, [])
        self.assertEqual(client.get("/api/attendance/classes/").data, [])
        self.assertEqual(
            client.get("/api/attendance/register/", {"classroom": self.room.id}).status_code, 400)
        self.assertTrue(self.as_user(self.teacher).get("/api/me/").data["is_class_teacher"])

    def test_removing_the_link_ends_access_at_once(self):
        link = self.teach(self.other_teacher, self.room, self.maths)
        link.delete()
        self.assertEqual(self.as_user(self.other_teacher).get("/api/assignments/").data, [])

    def test_form_choices(self):
        self.teach(self.other_teacher, self.room, self.maths)
        # A link inside their own class must not shorten the list of subjects there.
        self.teach(self.other_teacher, self.other_room, self.maths)
        data = self.as_user(self.other_teacher).get("/api/assignments/choices/").data
        self.assertEqual([c["name"] for c in data], ["Grade 4", "Grade 5"])
        self.assertEqual([s["name"] for s in data[0]["subjects"]], ["Mathematics"])
        self.assertEqual(len(data[1]["subjects"]), Subject.objects.count())

    # Private files

    def test_only_the_right_people_open_a_pdf(self):
        sid = self.submit(pdf=pdf()).data["id"]
        url = f"/api/assignments/submissions/{sid}/pdf/"
        for user, code in ((self.teacher, 200), (self.parent, 200), (self.other_teacher, 404),
                           (self.other_parent, 404), (self.admin, 403), (self.bursar, 403)):
            res = self.as_user(user).get(url)
            self.assertEqual(res.status_code, code, user)
            if code == 200:
                self.assertEqual(b"".join(res.streaming_content), b"%PDF-1.4 my work")
            res.close()
        self.assertEqual(APIClient().get(url).status_code, 401)
        mine = f"/api/student/submissions/{sid}/pdf/"
        res = self.as_student().get(mine)
        self.assertEqual(res.status_code, 200)
        res.close()
        self.assertEqual(self.as_student(self.other_parent, self.other_link).get(mine).status_code, 404)

    # The teacher's PDF

    def set_work(self, **data):
        """Sends the form the way a browser does when it includes a file."""
        return self.as_user(self.teacher).post("/api/assignments/", {
            "classroom": self.room.id, "subject": self.maths.id, "title": "Plants",
            "due_date": str(self.today), "max_marks": "", **data}, format="multipart")

    def test_teacher_attaches_a_pdf(self):
        self.assertEqual(self.set_work().status_code, 400)  # no instructions and no PDF
        self.assertEqual(self.set_work(pdf=pdf(b"not a pdf")).status_code, 400)
        res = self.set_work(pdf=pdf(b"%PDF-questions"))
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.data["has_pdf"])
        self.assertNotIn("pdf", res.data)
        self.assertIsNone(res.data["max_marks"])

    def test_only_the_right_people_open_the_question_pdf(self):
        pk = self.set_work(pdf=pdf(b"%PDF-questions")).data["id"]
        for user, code in ((self.teacher, 200), (self.parent, 200), (self.other_teacher, 404),
                           (self.other_parent, 404), (self.admin, 403), (self.bursar, 403)):
            res = self.as_user(user).get(f"/api/assignments/{pk}/pdf/")
            self.assertEqual(res.status_code, code, user)
            res.close()
        url = f"/api/student/assignments/{pk}/pdf/"
        res = self.as_student().get(url)
        self.assertEqual(b"".join(res.streaming_content), b"%PDF-questions")
        res.close()
        self.assertEqual(self.as_student(self.other_parent, self.other_link).get(url).status_code, 404)
        self.assertEqual(self.as_student().get(f"/api/student/assignments/{self.work.id}/pdf/").status_code, 404)

    def test_question_pdf_is_kept_swapped_and_removed(self):
        pk = self.set_work(pdf=pdf(b"%PDF-one")).data["id"]

        def path():
            return Path(Assignment.objects.get(pk=pk).pdf.path)

        def change(**data):
            with self.captureOnCommitCallbacks(execute=True):
                return self.as_user(self.teacher).patch(
                    f"/api/assignments/{pk}/", data, format="multipart")

        first = path()
        change(title="Plants again")
        self.assertEqual(path(), first)
        change(pdf=pdf(b"%PDF-two"))
        second = path()
        self.assertFalse(first.exists())
        self.assertEqual(second.read_bytes(), b"%PDF-two")
        self.assertEqual(change(remove_pdf="true").status_code, 400)  # nothing would be left
        self.assertTrue(second.exists())
        res = change(remove_pdf="true", instructions="Draw a plant")
        self.assertEqual((res.status_code, res.data["has_pdf"]), (200, False))
        self.assertFalse(second.exists())

    def test_deleting_an_assignment_deletes_its_pdf(self):
        pk = self.set_work(pdf=pdf()).data["id"]
        file = Path(Assignment.objects.get(pk=pk).pdf.path)
        with self.captureOnCommitCallbacks(execute=True):
            self.as_user(self.teacher).delete(f"/api/assignments/{pk}/")
        self.assertFalse(file.exists())

    # Parent and dashboard

    def test_parent_sees_own_childs_homework(self):
        self.submit()
        data = self.as_user(self.parent).get("/api/assignments/children/").data
        self.assertEqual([c["first_name"] for c in data], ["Amina"])
        self.assertEqual(data[0]["assignments"][0]["submission"]["text"], "My answer")

    def test_dashboard_figures(self):
        self.assignment(self.room, days=-1)
        due = self.as_user(self.parent).get("/api/summary/").data["due"]
        self.assertEqual(due, {"value": "1", "note": "1 overdue"})
        self.submit()
        self.assertEqual(self.as_user(self.parent).get("/api/summary/").data["due"]["value"], "0")
        teacher = self.as_user(self.teacher).get("/api/summary/").data
        self.assertEqual((teacher["to_mark"]["value"], teacher["submissions"][0]["status"]), ("1", "On time"))
        other = self.as_user(self.other_teacher).get("/api/summary/").data
        self.assertEqual((other["to_mark"]["value"], other["submissions"]), ("0", []))
