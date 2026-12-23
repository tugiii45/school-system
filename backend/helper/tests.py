import json
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient, APITestCase

from accounts.models import User
from assignments.models import Assignment
from school.models import Classroom, Guardianship, Learner, School, Subject, SubjectTeacher
from students.authentication import StudentToken

from . import ai
from .models import HelperPermission, HelperSettings, Question
from .safety import SAFE_REPLY, hide_details, is_worrying


@override_settings(HELPER_AI="practice")
class HelperTests(APITestCase):
    def setUp(self):
        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role)

        self.admin, self.bursar = user("admin1", "admin"), user("b1", "bursar")
        self.class_teacher, self.maths_teacher = user("t1", "teacher"), user("t2", "teacher")
        self.stranger = user("t3", "teacher")
        self.mother, self.father = user("p1", "parent"), user("p2", "parent")
        self.other_parent = user("p3", "parent")
        school = School.get()
        maths = Subject.objects.get_or_create(school=school, name="Mathematics")[0]
        self.room = Classroom.objects.create(
            school=school, grade=4, class_teacher=self.class_teacher)
        SubjectTeacher.objects.create(
            classroom=self.room, subject=maths, teacher=self.maths_teacher)
        self.amina, self.brian = (
            Learner.objects.create(
                school=school, admission_number=f"ADM-{name}", first_name=name, last_name="Hassan",
                gender="F", classroom=self.room,
                admitted_on=timezone.localdate() - timedelta(days=50))
            for name in ("Amina", "Brian"))
        self.link, self.father_link, self.other_link = (
            Guardianship.objects.create(
                learner=learner, parent=parent, relationship="guardian", consent_at=timezone.now())
            for learner, parent in (
                (self.amina, self.mother), (self.amina, self.father),
                (self.brian, self.other_parent)))
        HelperPermission.objects.create(link=self.link)
        self.work = Assignment.objects.create(
            classroom=self.room, subject=maths, title="Fractions", instructions="Work out 1/4 + 2/4",
            due_date=timezone.localdate() + timedelta(days=2))
        self.url = f"/api/student/assignments/{self.work.id}/helper/"

    def child(self, link=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {StudentToken.for_link(link or self.link)}")
        return client

    def as_user(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def ask(self, text="How do I start?", link=None):
        return self.child(link).post(self.url, {"question": text})

    # --- the chat

    def test_child_asks_and_reads_the_chat_again(self):
        first = self.ask()
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["left"], 9)
        self.assertTrue(first.data["practice"])
        self.assertTrue(first.data["questions"][0]["answer"])
        self.assertEqual(len(self.child().get(self.url).data["questions"]), 1)

    def test_each_child_sees_only_their_own_chat(self):
        HelperPermission.objects.create(link=self.other_link)
        self.ask()
        self.assertEqual(self.child(self.other_link).get(self.url).data["questions"], [])

    def test_only_a_child_with_the_homework_can_ask(self):
        for user in (self.mother, self.class_teacher, self.admin):
            self.assertEqual(self.as_user(user).get(self.url).status_code, 403)
        self.assertEqual(APIClient().post(self.url, {"question": "x"}).status_code, 401)
        room = Classroom.objects.create(school=School.get(), grade=5)
        Assignment.objects.filter(pk=self.work.pk).update(classroom=room)
        self.assertEqual(self.ask().status_code, 404)

    def test_empty_and_very_long_questions_are_refused(self):
        self.assertEqual(self.ask("  ").status_code, 400)
        self.assertEqual(self.ask("a" * 1001).status_code, 400)

    # --- who may use it

    def test_parent_must_allow_it_and_can_stop_it(self):
        self.assertIn("parent", self.child(self.father_link).get(self.url).data["blocked"])
        self.assertEqual(self.ask(link=self.father_link).status_code, 400)
        path = f"/api/helper/children/{self.father_link.id}/permission/"
        self.assertEqual(self.as_user(self.mother).post(path, {"allow": True}).status_code, 404)
        self.assertEqual(self.as_user(self.father).post(path, {"allow": True}).status_code, 200)
        self.assertEqual(self.ask(link=self.father_link).status_code, 200)
        self.as_user(self.father).post(path, {"allow": False})
        self.assertEqual(self.ask(link=self.father_link).status_code, 400)

    def test_teacher_can_switch_it_off_for_one_assignment(self):
        path = f"/api/assignments/{self.work.id}/"
        teacher = self.as_user(self.maths_teacher)
        self.assertEqual(teacher.patch(path, {"ai_helper": "false"}).status_code, 200)
        self.assertEqual(self.ask().status_code, 400)
        # Changing something else must not switch it back on or off.
        teacher.patch(path, {"title": "More fractions"})
        self.work.refresh_from_db()
        self.assertFalse(self.work.ai_helper)

    def test_administrator_sets_the_limit_and_can_switch_it_off(self):
        admin = self.as_user(self.admin)
        self.assertEqual(admin.patch("/api/helper/settings/", {"daily_limit": 0}).status_code, 400)
        admin.patch("/api/helper/settings/", {"daily_limit": 2}, format="json")
        self.assertEqual(self.ask().data["left"], 1)
        self.assertEqual(self.ask().data["left"], 0)
        self.assertIn("today", str(self.ask().data))
        Question.objects.update(asked_at=timezone.now() - timedelta(days=1))
        self.assertEqual(self.ask().status_code, 200)
        admin.patch("/api/helper/settings/", {"is_on": False}, format="json")
        self.assertEqual(self.ask().status_code, 400)
        for user in (self.class_teacher, self.mother, self.bursar):
            self.assertEqual(self.as_user(user).get("/api/helper/settings/").status_code, 403)

    def test_one_question_at_a_time(self):
        waiting = Question.objects.create(
            assignment=self.work, learner=self.amina, question="First")
        self.assertIn("Wait", str(self.ask().data))
        # An old one that never got its answer, for example after a power cut, blocks nobody.
        waiting.asked_at = timezone.now() - timedelta(minutes=6)
        waiting.save()
        self.assertEqual(self.ask().status_code, 200)

    # --- what the AI is told

    def test_ai_gets_the_homework_and_the_chat_but_no_private_details(self):
        with patch.dict(ai.SERVICES, practice=lambda rules, m: seen.append((rules, m)) or "Hint"):
            seen = []
            self.ask("I am AMINA Hassan, adm-Amina ADM-Amina, call 0712 345 678 or a@b.co.ke")
            self.ask("What next?")
        rules, messages = seen[1]
        self.assertIn("1/4 + 2/4", rules)
        self.assertIn("Grade 4", rules)
        self.assertEqual([m["role"] for m in messages], ["user", "assistant", "user"])
        sent = json.dumps(seen).lower()
        for private in ("amina", "hassan", "0712", "a@b.co.ke"):
            self.assertNotIn(private, sent)

    def test_failed_answer_does_not_use_up_a_question(self):
        def broken(rules, messages):
            raise ai.HelperProblem("Can't reach Ollama.")

        with patch.dict(ai.SERVICES, practice=broken), self.assertLogs("helper.views") as logs:
            answer = self.ask()
        self.assertEqual(answer.status_code, 500)
        self.assertNotIn("Ollama", str(answer.data))  # the child gets simple words
        self.assertIn("Ollama", logs.output[0])  # the developer gets the reason
        self.assertEqual(self.child().get(self.url).data["left"], 10)

    # --- worrying messages

    def test_worrying_message_goes_to_the_school_and_never_to_the_ai(self):
        with patch.dict(ai.SERVICES, practice=lambda *a: self.fail("The AI was asked")):
            answer = self.ask("my uncle is hurting me")
        self.assertEqual(answer.data["safe_reply"], SAFE_REPLY)
        self.assertEqual(answer.data["left"], 10)
        # Nobody at home can read it back, on the parent's page or in the child's view.
        self.assertEqual(self.child().get(self.url).data["questions"], [])
        for parent in (self.mother, self.father):
            self.assertNotIn(
                "uncle", json.dumps(self.as_user(parent).get("/api/helper/children/").data))
        for user, count in (
            (self.admin, 1), (self.class_teacher, 1), (self.maths_teacher, 0), (self.stranger, 0)):
            client = self.as_user(user)
            self.assertEqual(len(client.get("/api/helper/worries/").data), count)
            self.assertEqual(client.get("/api/summary/").data["worries"], count)
        self.assertEqual(self.as_user(self.maths_teacher).get("/api/helper/chats/").data, [])
        for user in (self.mother, self.bursar):
            self.assertEqual(self.as_user(user).get("/api/helper/worries/").status_code, 403)
        self.assertNotIn("worries", self.as_user(self.mother).get("/api/summary/").data)

    def test_worrying_message_gets_through_when_questions_are_used_up(self):
        HelperSettings.objects.update_or_create(pk=1, defaults={"daily_limit": 1})
        self.ask()
        self.assertEqual(self.ask("I want to die").data["safe_reply"], SAFE_REPLY)

    def test_the_ai_can_raise_the_alarm_too(self):
        with patch.dict(ai.SERVICES, practice=lambda *a: "[ADULT]"):
            answer = self.ask("something the word list does not know")
        self.assertEqual(answer.data["safe_reply"], SAFE_REPLY)
        self.assertEqual(Question.objects.get().is_worrying, True)

    def test_follow_up(self):
        self.ask("I want to die")
        path = f"/api/helper/worries/{Question.objects.get().id}/follow-up/"
        self.assertEqual(self.as_user(self.maths_teacher).post(path).status_code, 404)
        self.assertEqual(
            self.as_user(self.class_teacher).post(path).data["followed_up_by"], "t1")
        self.assertEqual(self.as_user(self.admin).get("/api/summary/").data["worries"], 0)
        self.assertEqual(len(self.as_user(self.admin).get("/api/helper/worries/").data), 1)

    # --- reading the chats

    def test_teachers_and_parents_read_only_their_own_chats(self):
        self.ask()
        for user, count in ((self.class_teacher, 1), (self.maths_teacher, 1), (self.stranger, 0)):
            self.assertEqual(len(self.as_user(user).get("/api/helper/chats/").data), count)
        self.assertEqual(self.as_user(self.bursar).get("/api/helper/chats/").status_code, 403)
        for user, count in ((self.mother, 1), (self.father, 1), (self.other_parent, 0)):
            children = self.as_user(user).get("/api/helper/children/").data
            self.assertEqual(len(children[0]["chats"]), count)


class SafetyTests(SimpleTestCase):
    def test_worrying_words(self):
        for text in (
            "I want to  kill myself", "sometimes i don’t want to live", "He touches me at night",
            "nataka kufa", "Baba ananipiga kila siku", "I am scared to go home",
        ):
            self.assertTrue(is_worrying(text), text)
        for text in (
            "How many cows were killed by the drought?", "Hit the key fraction 3/4",
            "My pencil is cutting badly", "What is a private school?",
            "How do I draw a rapid river?", "Nipe mfano wa kitenzi",
        ):
            self.assertFalse(is_worrying(text), text)

    def test_sums_are_left_alone(self):
        learner = Learner(admission_number="25", first_name="Amina", last_name="Hassan")
        self.assertEqual(hide_details("25 x 4000000", learner), "25 x 4000000")


class FakeAI(BaseHTTPRequestHandler):
    status, reply = 200, {}

    def do_POST(self):
        size = int(self.headers["Content-Length"])
        FakeAI.seen = (self.path, json.loads(self.rfile.read(size)))
        body = json.dumps(self.reply).encode()
        self.send_response(self.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class OllamaTests(SimpleTestCase):
    """Talks to a pretend Ollama that answers in the real one's format."""

    def setUp(self):
        server = HTTPServer(("127.0.0.1", 0), FakeAI)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        chosen = override_settings(
            HELPER_AI="ollama", OLLAMA_MODEL="small",
            OLLAMA_URL=f"http://127.0.0.1:{server.server_port}")
        chosen.enable()
        self.addCleanup(chosen.disable)

    def ask(self, status, reply):
        FakeAI.status, FakeAI.reply = status, reply
        return ai.ask("Rules", [{"role": "user", "content": "Help"}])

    def test_answer_is_cleaned(self):
        text = "<think>hmm</think>\n# Hint\nCount the **top** numbers. 2 * 3 * 4"
        answer = self.ask(200, {"message": {"role": "assistant", "content": text}, "done": True})
        self.assertEqual(answer, "Hint\nCount the top numbers. 2 * 3 * 4")
        path, body = FakeAI.seen
        self.assertEqual(path, "/api/chat")
        self.assertEqual(body["messages"][0], {"role": "system", "content": "Rules"})
        self.assertFalse(body["stream"])

    def test_problems_say_what_to_do(self):
        with self.assertRaisesMessage(ai.HelperProblem, "ollama pull small"):
            self.ask(404, {"error": "model 'small' not found"})
        with self.assertRaisesMessage(ai.HelperProblem, "empty"):
            self.ask(200, {"message": {"content": ""}})
        with override_settings(OLLAMA_URL="http://127.0.0.1:9"):
            with self.assertRaisesMessage(ai.HelperProblem, "Is it running"):
                self.ask(200, {})
        with override_settings(HELPER_AI="gpt"):
            with self.assertRaisesMessage(ai.HelperProblem, "practice, ollama or claude"):
                self.ask(200, {})
        with override_settings(HELPER_AI="claude", ANTHROPIC_API_KEY=""):
            with self.assertRaisesMessage(ai.HelperProblem, "ANTHROPIC_API_KEY"):
                self.ask(200, {})
