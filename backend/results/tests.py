from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from school.models import Classroom, Guardianship, Learner, School, Subject, SubjectTeacher, Term

from .calc import share_by_level, whole
from .models import Exam, Mark, MarkSheet
from .report import rooms_in


class ResultTests(APITestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role)

        self.admin, self.bursar = user("admin1", "admin"), user("b1", "bursar")
        self.teacher, self.maths_teacher = user("t1", "teacher"), user("t2", "teacher")
        self.parent, self.other_parent = user("p1", "parent"), user("p2", "parent")
        self.school, today = School.get(), timezone.localdate()
        self.room = Classroom.objects.create(school=self.school, grade=4, class_teacher=self.teacher)
        self.other_room = Classroom.objects.create(school=self.school, grade=5)
        self.maths = Subject.objects.get(name="Mathematics")
        self.english = Subject.objects.get(name="English")
        SubjectTeacher.objects.create(
            classroom=self.room, subject=self.maths, teacher=self.maths_teacher)
        self.amina, self.brian = self.learner("Amina"), self.learner("Brian")
        Guardianship.objects.create(learner=self.amina, parent=self.parent, relationship="mother")
        Guardianship.objects.create(learner=self.brian, parent=self.other_parent, relationship="father")
        self.term = Term.objects.create(
            school=self.school, year=2026, number=3, start_date=today - timedelta(days=60),
            end_date=today + timedelta(days=10))
        self.mid = Exam.objects.create(term=self.term, name="Mid Term")
        self.end = Exam.objects.create(term=self.term, name="End Term")

    def learner(self, name):
        return Learner.objects.create(
            school=self.school, admission_number=name, first_name=name, last_name="X",
            gender="F", classroom=self.room)

    def call(self, user, method, path, data=None):
        self.client.force_authenticate(user)
        return getattr(self.client, method)(f"/api/results/{path}", data, format="json")

    def save(self, user, scores, exam=None, subject=None, room=None, out_of=100):
        """Scores are {learner: number, None for empty, or "absent"}."""
        return self.call(user, "post", "sheet/", {
            "exam": (exam or self.mid).id, "classroom": (room or self.room).id,
            "subject": (subject or self.maths).id, "out_of": out_of,
            "marks": [
                {"learner": x.id, "score": None if s == "absent" else s, "absent": s == "absent"}
                for x, s in scores.items()
            ]})

    def publish(self, exam=None, value=True):
        return self.call(self.admin, "patch", f"exams/{(exam or self.mid).id}/", {"is_published": value})

    def class_results(self, user=None):
        return self.call(user or self.teacher, "get", f"class/?classroom={self.room.id}&term={self.term.id}")

    def result_of(self, learner):
        return next(x for x in self.class_results().data["learners"] if x["id"] == learner.id)

    # Who may enter marks

    def test_who_enters_marks(self):
        ok = {self.amina: 70}
        self.assertEqual(self.save(self.maths_teacher, ok).status_code, 200)
        self.assertEqual(self.save(self.maths_teacher, ok, subject=self.english).status_code, 400)
        self.assertEqual(self.save(self.teacher, ok, subject=self.english).status_code, 200)
        self.assertEqual(self.save(self.admin, ok).status_code, 200)
        self.assertEqual(self.save(self.maths_teacher, {}, room=self.other_room).status_code, 400)
        for user in (self.parent, self.bursar):
            self.assertEqual(self.save(user, ok).status_code, 403)
        blocked = self.call(self.maths_teacher, "get",
            f"sheet/?exam={self.mid.id}&classroom={self.room.id}&subject={self.english.id}")
        self.assertEqual(blocked.status_code, 400)

    def test_only_admin_manages_exams_and_levels(self):
        for user in (self.teacher, self.parent, self.bursar):
            self.assertEqual(self.call(user, "post", "exams/", {}).status_code, 403)
            self.assertEqual(self.call(user, "put", "levels/", []).status_code, 403)
            self.assertEqual(self.call(user, "get", f"exams/{self.mid.id}/progress/").status_code, 403)

    # Marks

    def test_mark_rules(self):
        self.assertEqual(self.save(self.teacher, {self.amina: 51}, out_of=50).status_code, 400)
        self.assertEqual(self.save(self.teacher, {self.amina: -1}).status_code, 400)
        stranger = self.learner("Zed")
        stranger.classroom = self.other_room
        stranger.save()
        self.assertEqual(self.save(self.teacher, {stranger: 5}).status_code, 400)
        res = self.save(self.teacher, {self.amina: 17.5, self.brian: "absent"}, out_of=20)
        self.assertEqual([(x["score"], x["absent"]) for x in res.data["learners"]], [(17.5, False), (None, True)])
        self.save(self.teacher, {self.amina: None}, out_of=20)  # emptied again
        self.assertEqual(Mark.objects.count(), 1)

    def test_published_marks_are_locked_until_unpublished(self):
        self.assertEqual(self.publish().status_code, 400)  # nothing to publish
        self.save(self.teacher, {self.amina: 70})
        self.assertEqual(self.publish().status_code, 200)
        self.assertEqual(self.save(self.teacher, {self.amina: 90}).status_code, 400)
        self.assertEqual(self.save(self.admin, {self.amina: 90}).status_code, 400)
        self.publish(value=False)
        self.assertEqual(self.save(self.teacher, {self.amina: 90}).status_code, 200)

    def test_exam_with_marks_is_safe(self):
        self.save(self.teacher, {self.amina: 70})
        self.assertEqual(self.call(self.admin, "delete", f"exams/{self.mid.id}/").status_code, 400)
        self.assertEqual(self.call(self.admin, "delete", f"exams/{self.end.id}/").status_code, 204)
        same = self.call(self.admin, "post", "exams/", {"term": self.term.id, "name": "mid term"})
        self.assertEqual(same.status_code, 400)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"/api/terms/{self.term.id}/").status_code, 400)

    # Sums

    def test_averages_and_levels(self):
        self.save(self.teacher, {self.amina: 30}, out_of=50)  # 60%
        self.save(self.teacher, {self.amina: 80}, exam=self.end)  # maths average 70
        self.save(self.teacher, {self.amina: 90}, subject=self.english)
        result = self.result_of(self.amina)
        self.assertEqual([(r["subject"], r["average"], r["level"]["code"]) for r in result["rows"]],
                         [("English", 90, "EE"), ("Mathematics", 70, "ME")])
        self.assertEqual((result["average"], result["level"]["code"]), (80, "EE"))
        self.assertIsNone(self.result_of(self.brian)["average"])

    def test_absent_is_left_out_and_not_zero(self):
        self.save(self.teacher, {self.amina: "absent"})
        self.save(self.teacher, {self.amina: 60}, exam=self.end)
        row = self.result_of(self.amina)["rows"][0]
        self.assertEqual((row["scores"][self.mid.id], row["average"]), (None, 60))

    def test_level_matches_the_rounded_percentage(self):
        self.assertEqual([whole(x) for x in (74.4, 74.5, 0.5, None)], [74, 75, 1, None])
        self.save(self.teacher, {self.amina: 149, self.brian: 148}, out_of=200)  # 74.5 and 74
        self.assertEqual(self.result_of(self.amina)["level"]["code"], "EE")
        self.assertEqual(self.result_of(self.brian)["level"]["code"], "ME")

    def test_admin_changes_the_ranges(self):
        rows = self.call(self.admin, "get", "levels/").data
        self.assertEqual([r["min_percent"] for r in rows], [75, 41, 21, 0])

        def change(*starts):
            return self.call(self.admin, "put", "levels/", [
                {**r, "min_percent": s} for r, s in zip(rows, starts)]).status_code

        self.assertEqual(change(80, 80, 30, 0), 400)
        self.assertEqual(change(80, 50, 30, 5), 400)
        self.assertEqual(change(101, 50, 30, 0), 400)
        self.assertEqual(self.call(self.admin, "put", "levels/", rows[:3]).status_code, 400)
        self.assertEqual(change(80, 50, 30, 0), 200)
        self.save(self.teacher, {self.amina: 76})
        self.assertEqual(self.result_of(self.amina)["level"]["code"], "ME")

    def test_shares_add_up_to_100(self):
        found = [{"position": p} for p in (1, 2, 3)]
        self.assertEqual(sum(s["percent"] for s in share_by_level(found)), 100)
        self.assertEqual(share_by_level([]), [])

    # Parents and report cards

    def report(self, user, learner):
        return self.call(user, "get", f"report/{learner.id}/{self.term.id}/").status_code

    def test_parent_sees_only_published_results_of_own_child(self):
        self.save(self.teacher, {self.amina: 70, self.brian: 50})
        self.save(self.teacher, {self.amina: 10}, exam=self.end)
        self.assertEqual(self.call(self.parent, "get", "children/").data[0]["reports"], [])
        self.assertEqual(self.report(self.parent, self.amina), 404)
        self.publish()
        children = self.call(self.parent, "get", "children/").data
        self.assertEqual([c["name"] for c in children], ["Amina X"])
        self.assertEqual(children[0]["reports"][0]["average"], 70)  # the unpublished 10 is hidden
        self.assertEqual(self.report(self.parent, self.amina), 200)
        self.assertEqual(self.report(self.parent, self.brian), 404)

    def test_who_opens_report_cards(self):
        self.save(self.teacher, {self.amina: 70})
        for user, code in ((self.admin, 200), (self.teacher, 200), (self.maths_teacher, 404), (self.bursar, 403)):
            self.assertEqual(self.report(user, self.amina), code, user)
        path = f"class/pdf/?classroom={self.room.id}&term={self.term.id}"
        self.assertEqual(self.call(self.teacher, "get", path).content[:5], b"%PDF-")
        self.assertEqual(self.call(self.maths_teacher, "get", path).status_code, 400)
        self.assertEqual(self.class_results(self.maths_teacher).status_code, 400)

    def test_old_report_card_keeps_the_old_class(self):
        self.save(self.teacher, {self.amina: 70})
        self.amina.classroom = Classroom.objects.create(school=School.get(), grade=9, stream="New")
        self.amina.save()
        self.assertEqual(rooms_in([self.amina], self.term), {self.amina.id: self.room})
        self.assertEqual(self.report(self.admin, self.amina), 200)

    def test_comments(self):
        def comment(user, words):
            return self.call(user, "post", "comment/", {
                "learner": self.amina.id, "term": self.term.id, "comment": words}).status_code

        self.save(self.teacher, {self.amina: 70})
        self.assertEqual(comment(self.teacher, "Works hard <b>& smiles"), 200)
        self.assertEqual(comment(self.admin, "Keep it up"), 200)
        self.assertEqual(comment(self.maths_teacher, "No"), 400)
        self.assertEqual(comment(self.parent, "No"), 403)
        result = self.result_of(self.amina)
        self.assertEqual((result["teacher_comment"], result["head_comment"]), ("Works hard <b>& smiles", "Keep it up"))
        self.assertEqual(self.report(self.teacher, self.amina), 200)  # odd characters don't break the PDF

    # Dashboard

    def test_dashboard(self):
        def summary(user):
            self.client.force_authenticate(user)
            return self.client.get("/api/summary/").data

        self.assertEqual(summary(self.teacher)["need_support"]["value"], "–")
        self.save(self.teacher, {self.amina: 70, self.brian: 10})
        self.assertEqual(summary(self.teacher)["need_support"]["value"], "1")
        self.assertEqual([p["percent"] for p in summary(self.admin)["performance"]], [0, 50, 0, 50])
        self.assertEqual(summary(self.parent)["average"]["value"], "–")
        self.publish()
        data = summary(self.parent)
        self.assertEqual((data["average"]["value"], len(data["results"])), ("70%", 1))

    def test_progress(self):
        self.save(self.teacher, {self.amina: 70})
        data = self.call(self.admin, "get", f"exams/{self.mid.id}/progress/").data
        self.assertEqual((data[0]["learners"], data[0]["subjects"]), (2, [{"name": "Mathematics", "entered": 1}]))
        self.assertEqual(MarkSheet.objects.get().saved_by, self.teacher)
