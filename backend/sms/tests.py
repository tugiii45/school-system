from datetime import timedelta
from io import StringIO
from unittest.mock import patch

import pyotp
import requests
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import PasswordCode, TwoStep, User
from attendance.models import AttendanceRecord
from fees import services as fee_services
from fees.models import Charge
from school.models import Classroom, Guardianship, Learner, School, Term

from . import messages, provider, services
from .models import SmsMessage, SmsSettings

PRACTICE = {
    "SMS_SERVICE": "practice", "SMS_TEST_NUMBER": "", "SMS_LIVE": False, "SMS_TEST_LIMIT": 5,
    "MOBILESASA_TOKEN": "", "MOBILESASA_SENDER": "MOBILESASA", "MPESA_ENV": "sandbox",
    "AT_USERNAME": "sandbox", "AT_API_KEY": "", "AT_SENDER": "",
}
TEST = {"SMS_SERVICE": "mobilesasa", "SMS_TEST_NUMBER": "+254 700 111 222", "MOBILESASA_TOKEN": "t"}
LIVE = {"SMS_SERVICE": "mobilesasa", "SMS_LIVE": True, "MOBILESASA_TOKEN": "t"}
SANDBOX = {"SMS_SERVICE": "africastalking", "AT_API_KEY": "k"}


class NowThread:
    """Runs the background work at once, so that a test can see the result."""

    def __init__(self, target, args):
        self.start = lambda: target(*args)


class Answer:
    def __init__(self, data, status_code=200):
        self.data, self.status_code, self.ok = data, status_code, status_code < 400

    def json(self):
        if self.data is None:
            raise ValueError
        return self.data


class SmsCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.enterContext(override_settings(**PRACTICE))
        self.printed = self.enterContext(patch("builtins.print"))
        # No test may ever reach the real company.
        self.post = self.enterContext(patch("sms.provider.requests.post"))
        self.post.return_value = Answer({"status": True, "responseCode": "0200", "messageId": "abc"})
        self.enterContext(patch("sms.services.threading.Thread", NowThread))
        self.enterContext(patch("sms.services.connection"))

        def user(name, role, phone=""):
            return User.objects.create_user(
                name, password="a-test-pass-123", role=role, phone=phone, first_name=name, last_name="X")

        self.admin, self.bursar = user("a1", "admin", "0711000001"), user("b1", "bursar", "0711000002")
        self.teacher = user("t1", "teacher", "0711000003")
        self.mother, self.father = user("0712000001", "parent", "0712000001"), user("p2", "parent", "0712000002")
        school, today = School.get(), timezone.localdate()
        school.name, school.phone = "Turevia Academy", "0720000000"
        school.save()
        self.room = Classroom.objects.create(school=school, grade=4, class_teacher=self.teacher)
        self.term = Term.objects.create(
            school=school, year=2026, number=3, start_date=today - timedelta(days=30),
            end_date=today + timedelta(days=30))
        self.amina, self.brian = (
            Learner.objects.create(
                school=school, admission_number=f"ADM{i}", first_name=name, last_name="Hassan",
                gender="F", classroom=self.room)
            for i, name in enumerate(("Amina", "Brian"), 1))
        for learner, parent in ((self.amina, self.mother), (self.amina, self.father), (self.brian, self.father)):
            Guardianship.objects.create(learner=learner, parent=parent, relationship="guardian")

    def call(self, user, method, path, data=None):
        self.client.force_authenticate(user)
        with self.captureOnCommitCallbacks(execute=True):
            return getattr(self.client, method)(f"/api/{path}", data, format="json")

    def register(self, amina, brian="present", date=None):
        return self.call(self.teacher, "post", "attendance/register/", {
            "classroom": self.room.id, "date": str(date or timezone.localdate()),
            "marks": [{"learner": self.amina.id, "status": amina}, {"learner": self.brian.id, "status": brian}]})

    def rows(self, **filters):
        return list(SmsMessage.objects.filter(**filters).order_by("id"))

    def owes(self, learner, amount):
        Charge.objects.create(learner=learner, term=self.term, kind="extra", name="Trip", amount=amount)

    def sent_phones(self):
        return [c.kwargs["json"]["phone"] for c in self.post.call_args_list]


class AbsenceTests(SmsCase):
    def test_both_parents_hear_once(self):
        self.register("absent")
        self.register("absent")
        rows = self.rows()
        self.assertEqual([(r.kind, r.phone, r.status) for r in rows],
                         [("absence", "0712000001", "practice"), ("absence", "0712000002", "practice")])
        self.assertIn("Amina Hassan was marked absent today", rows[0].text)
        self.assertIn("0720000000", rows[0].text)
        self.assertEqual(rows[0].parts, 1)
        self.post.assert_not_called()

    def test_present_late_and_excused_send_nothing(self):
        self.register("late", "excused")
        self.assertEqual(self.rows(), [])

    def test_correction_tells_the_parents_and_absent_again_too(self):
        self.register("absent")
        self.register("late")
        self.register("late")
        self.assertEqual([r.kind for r in self.rows()], ["absence"] * 2 + ["arrived"] * 2)
        self.register("absent")
        self.assertEqual(len(self.rows(kind="absence")), 4)

    def test_an_older_register_sends_nothing(self):
        self.register("absent", date=timezone.localdate() - timedelta(days=1))
        self.assertEqual(self.rows(), [])

    def test_no_phone_and_no_parent_are_shown_as_not_sent(self):
        User.objects.filter(pk=self.father.pk).update(phone="12345")
        self.register("present", "absent")
        self.assertEqual(self.rows()[0].status, "failed")
        Guardianship.objects.all().delete()
        SmsMessage.objects.all().delete()
        self.register("present", "absent")
        self.assertIn("No parent", self.rows()[0].problem)

    def test_closed_accounts_and_shared_phones(self):
        User.objects.filter(pk=self.father.pk).update(phone="+254712000001")
        self.register("absent")
        self.assertEqual(len(self.rows()), 1)
        User.objects.filter(pk=self.mother.pk).update(is_active=False)
        SmsMessage.objects.all().delete()
        self.register("present")
        self.register("absent")
        self.assertEqual([r.person for r in self.rows()], [self.father])

    def test_switch(self):
        SmsSettings.objects.update_or_create(pk=1, defaults={"absence": False})
        self.register("absent")
        self.assertEqual(self.rows(), [])

    def test_a_broken_sms_part_never_stops_the_register(self):
        with patch("attendance.views.attendance_saved", side_effect=RuntimeError), self.assertLogs("django", "ERROR"):
            self.assertEqual(self.register("absent").status_code, 200)
        self.assertEqual(AttendanceRecord.objects.filter(status="absent").count(), 1)


class FeeSmsTests(SmsCase):
    def pay(self, amount=1000, **more):
        return self.call(self.bursar, "post", "fees/payments/", {
            "learner": self.amina.id, "amount": amount, "method": "cash",
            "paid_on": str(timezone.localdate()), **more})

    def paybill(self, account, code="ABC123", amount="500"):
        with self.captureOnCommitCallbacks(execute=True):
            return fee_services.paybill_received(
                {"TransID": code, "TransAmount": amount, "BillRefNumber": account})

    def test_payment_with_balance(self):
        self.owes(self.amina, 3000)
        self.assertEqual(self.pay().status_code, 201)
        rows = self.rows()
        self.assertEqual(len(rows), 2)
        self.assertIn("we received KES 1,000 for Amina Hassan (ADM1)", rows[0].text)
        self.assertIn("Balance to pay: KES 2,000.", rows[0].text)
        self.pay(2000)
        self.assertIn("Nothing left to pay.", self.rows()[-1].text)
        self.pay(50)
        self.assertIn("Paid in advance: KES 50.", self.rows()[-1].text)

    def test_paybill_once_and_after_matching(self):
        self.paybill("ADM1")
        self.paybill("ADM1")  # Safaricom repeats itself
        self.assertEqual(len(self.rows()), 2)
        self.assertTrue(self.rows()[0].text.startswith("TEST PAYMENT."))
        lost = self.paybill("wrong", "XYZ")
        self.assertEqual(len(self.rows()), 2)
        self.call(self.bursar, "post", f"fees/payments/{lost.id}/assign/", {"learner": self.brian.id})
        self.assertEqual(len(self.rows()), 3)

    def test_a_broken_sms_part_never_loses_money(self):
        with patch("fees.services.payment_received", side_effect=RuntimeError), self.assertLogs("django", "ERROR"):
            self.assertEqual(self.pay().status_code, 201)

    def remind(self, user=None, **more):
        return self.call(user or self.bursar, "post", "sms/reminders/",
                         {"learners": [self.amina.id, self.brian.id], **more})

    def test_reminders_go_only_to_those_who_owe_and_once_a_day(self):
        self.owes(self.amina, 4500)
        look = self.remind(preview=True).data
        self.assertEqual((look["learners"], look["messages"], look["reminded"]), (1, 2, 0))
        self.assertIn("KES 4,500", look["example"])
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.remind().data["sent"], 2)
        self.assertEqual(self.remind().data["sent"], 0)
        self.assertEqual(self.remind(preview=True).data["reminded"], 1)
        SmsMessage.objects.update(created_at=timezone.now() - timedelta(days=2))
        self.assertEqual(self.remind().data["sent"], 2)

    def test_reminder_counts_missing_phones(self):
        self.owes(self.brian, 100)
        User.objects.filter(pk=self.father.pk).update(phone="")
        look = self.remind(preview=True).data
        self.assertEqual((look["learners"], look["no_phone"]), (0, 1))

    def test_only_the_bursar_and_only_when_on(self):
        for user in (self.admin, self.teacher, self.mother):
            self.assertEqual(self.remind(user).status_code, 403)
        SmsSettings.objects.update_or_create(pk=1, defaults={"reminder": False})
        self.assertEqual(self.remind().status_code, 400)

    @override_settings(MPESA_ENV="production", MPESA_SHORTCODE="123456")
    def test_live_reminder_names_the_paybill(self):
        self.owes(self.amina, 4500)
        self.assertIn("Paybill 123456, account ADM1.", self.remind(preview=True).data["example"])


class SendingTests(SmsCase):
    def test_test_mode_sends_everything_to_one_phone(self):
        with override_settings(**TEST):
            self.register("absent")
        self.assertEqual(self.sent_phones(), ["0700111222"] * 2)
        self.assertEqual(self.rows()[0].phone, "0712000001")
        self.assertEqual((self.rows()[0].status, self.rows()[0].reference), ("sent", "abc"))
        self.assertEqual(self.post.call_args.kwargs["headers"], {"Authorization": "Bearer t"})

    def test_test_mode_has_a_daily_limit(self):
        with override_settings(**{**TEST, "SMS_TEST_LIMIT": 1}):
            self.register("absent")
        self.assertEqual(self.post.call_count, 1)
        self.assertIn("Test limit", self.rows()[1].problem)

    def test_nothing_real_is_sent_until_someone_says_where(self):
        for number in ("", "07XXXXXXXX"):
            with override_settings(**{**TEST, "SMS_TEST_NUMBER": number}):
                self.assertEqual(services.mode(), "blocked")
                self.register("absent")
                self.register("present")
        # A mistyped test number blocks, even when live sending is on.
        with override_settings(**{**LIVE, "SMS_TEST_NUMBER": "0712"}):
            self.register("absent")
        self.post.assert_not_called()

    def test_live_goes_to_parents_but_never_to_demo_accounts(self):
        User.objects.filter(pk=self.father.pk).update(username="demo_parent1")
        with override_settings(**LIVE):
            self.register("absent")
        self.assertEqual(self.sent_phones(), ["0712000001"])
        self.assertIn("Demo", self.rows()[1].problem)

    def test_a_refused_token_stops_the_rest(self):
        self.post.return_value = Answer({"status": False, "responseCode": "0401"}, 401)
        with override_settings(**LIVE):
            self.register("absent", "absent")
        self.assertEqual(self.post.call_count, 1)
        self.assertEqual([r.status for r in self.rows()], ["failed"] * 3)
        self.assertIn("token", self.rows()[2].problem)

    def test_one_bad_number_does_not_stop_the_rest(self):
        self.post.side_effect = [Answer({"status": False, "responseCode": "0422", "message": "Opted out"}, 422),
                                 Answer({"status": True})]
        with override_settings(**LIVE):
            self.register("absent")
        self.assertEqual([r.status for r in self.rows()], ["failed", "sent"])
        self.assertIn("Opted out", self.rows()[0].problem)

    def test_strange_answers_are_failures(self):
        for answer in (Answer(None, 502), Answer([], 200), Answer({"status": "true"}), requests.Timeout()):
            self.post.side_effect = [answer]
            with override_settings(**LIVE), self.assertRaises(provider.SmsProblem):
                provider.send("0712000001", "x")

    def test_retry_uses_the_corrected_number(self):
        User.objects.filter(pk=self.father.pk).update(phone="")
        self.register("present", "absent")
        row = self.rows()[0]
        self.assertEqual(self.call(self.admin, "post", f"sms/messages/{row.id}/retry/").status_code, 400)
        User.objects.filter(pk=self.father.pk).update(phone="0712000009")
        done = self.call(self.admin, "post", f"sms/messages/{row.id}/retry/")
        self.assertEqual((done.data["status"], done.data["phone"]), ("practice", "0712000009"))
        self.assertEqual(self.call(self.admin, "post", f"sms/messages/{row.id}/retry/").status_code, 400)

    def test_yesterdays_absence_cant_be_retried(self):
        row = SmsMessage(kind="absence", status="failed", person=self.mother,
                         about=timezone.localdate() - timedelta(days=1))
        self.assertFalse(row.can_retry)

    def test_left_behind_messages_are_marked(self):
        services.queue("payment", self.mother, "x")
        SmsMessage.objects.update(created_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.call(self.admin, "get", "sms/messages/").data[0]["status"], "failed")

    def test_page_is_for_the_administrator(self):
        for user in (self.bursar, self.teacher, self.mother):
            for path in ("sms/messages/", "sms/settings/"):
                self.assertEqual(self.call(user, "get", path).status_code, 403)

    def test_settings_and_search(self):
        self.assertEqual(self.call(self.admin, "patch", "sms/settings/", {"payment": False}).data["payment"], False)
        with override_settings(**TEST):
            self.register("absent")
            data = self.call(self.admin, "get", "sms/settings/").data
        self.assertEqual((data["mode"], data["test_number"], data["sent_this_month"]), ("test", "0700111222", 2))
        self.assertNotIn("t", [v for v in data.values()])
        self.assertEqual(len(self.call(self.admin, "get", "sms/messages/?search=0712000002 amina").data), 1)
        self.assertEqual(len(self.call(self.admin, "get", "sms/messages/?status=failed").data), 0)


def at_answer(code=101, status="Success", **more):
    person = {"statusCode": code, "status": status, "messageId": "AT1", **more}
    return Answer({"SMSMessageData": {"Message": "Sent to 1/1", "Recipients": [person]}}, 201)


class AfricasTalkingTests(SmsCase):
    def setUp(self):
        super().setUp()
        self.post.return_value = at_answer()

    def address(self):
        return self.post.call_args.args[0]

    def form(self):
        return self.post.call_args.kwargs["data"]

    def test_sandbox_goes_to_the_pretend_phone_and_is_not_a_real_sms(self):
        with override_settings(**{**SANDBOX, "SMS_TEST_NUMBER": "0700111222", "SMS_TEST_LIMIT": 1}):
            self.register("absent")
            data = self.call(self.admin, "get", "sms/settings/").data
        self.assertEqual(self.address(), "https://api.sandbox.africastalking.com/version1/messaging")
        self.assertEqual(self.post.call_count, 2)  # the daily limit is only for real SMS
        self.assertEqual((self.form()["username"], self.form()["to"]), ("sandbox", "+254700111222"))
        self.assertNotIn("from", self.form())
        self.assertEqual(self.post.call_args.kwargs["headers"]["apiKey"], "k")
        self.assertEqual([(r.status, r.sent_to, r.reference) for r in self.rows()],
                         [("practice", "0700111222", "AT1")] * 2)
        self.assertEqual((data["mode"], data["test_number"], data["sent_this_month"]), ("sandbox", "0700111222", 0))

    def test_sandbox_without_a_number_uses_the_parents(self):
        with override_settings(**SANDBOX):
            self.register("absent")
        self.assertEqual(self.form()["to"], "+254712000002")
        self.assertIn(".sandbox.", self.address())

    def test_live_username_follows_the_same_rules(self):
        own = {**SANDBOX, "AT_USERNAME": "turevia", "AT_SENDER": "TUREVIA"}
        with override_settings(**own):
            self.assertEqual(services.mode(), "blocked")
            self.register("absent")
        self.post.assert_not_called()
        with override_settings(**own, SMS_TEST_NUMBER="0700111222"):
            self.assertEqual(services.mode(), "test")
        SmsMessage.objects.all().delete()
        with override_settings(**own, SMS_LIVE=True):
            self.register("absent")
        self.assertEqual(self.address(), "https://api.africastalking.com/version1/messaging")
        self.assertEqual((self.form()["username"], self.form()["from"]), ("turevia", "TUREVIA"))
        self.assertEqual([r.status for r in self.rows()], ["sent"] * 2)

    def test_problems(self):
        no_one = Answer({"SMSMessageData": {"Message": "InvalidSenderId", "Recipients": []}}, 201)
        for answer, words, stop in (
            (Answer(None, 401), "refused the key", True), (no_one, "sender name", True),
            (at_answer(405, "InsufficientBalance"), "no SMS credit", True),
            (at_answer(403, "InvalidPhoneNumber"), "InvalidPhoneNumber", False),
            (Answer(None, 500), "error 500", False), (Answer({"SMSMessageData": "x"}), "error 200", False),
        ):
            self.post.return_value = answer
            with override_settings(**SANDBOX), self.assertRaises(provider.SmsProblem) as found:
                provider.send("0712000001", "x")
            self.assertIn(words, str(found.exception))
            self.assertEqual(found.exception.stop, stop)

    def test_missing_key(self):
        with override_settings(**{**SANDBOX, "AT_API_KEY": ""}):
            self.register("absent")
        self.post.assert_not_called()
        self.assertIn("AT_API_KEY", self.rows()[0].problem)

    def test_check_sms(self):
        out = StringIO()
        with override_settings(**SANDBOX), self.assertRaisesMessage(CommandError, "SMS_TEST_NUMBER"):
            call_command("check_sms", stdout=out)
        with override_settings(**SANDBOX, SMS_TEST_NUMBER="0700111222"):
            call_command("check_sms", stdout=out)
        self.assertIn("simulator", out.getvalue())
        self.assertNotIn("k)", out.getvalue())


class TextTests(SimpleTestCase):
    def test_plain(self):
        self.assertEqual(services.plain("Wanjirũ’s  Mũthoni – José"), "Wanjiru's Muthoni - Jose")

    def test_parts(self):
        self.assertEqual([SmsMessage(text="a" * n).parts for n in (1, 160, 161, 306, 307)], [1, 1, 2, 2, 3])


class ForgotTests(SmsCase):
    def ask(self, username):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/forgot/", {"username": username})

    def code(self):
        """The code as the parent would see it: it is printed in practice mode."""
        return self.printed.call_args.args[0].split("code is ")[1][:6]

    def reset(self, username, code, password="mango-blue-lion"):
        return self.client.post(
            "/api/forgot/reset/", {"username": username, "code": code, "new_password": password})

    def login(self, username, password):
        return self.client.post("/api/login/", {"username": username, "password": password})

    def test_whole_journey(self):
        old = self.login("0712000001", "a-test-pass-123").data["access"]
        self.assertEqual(self.ask("+254 712 000 001").status_code, 200)
        code = self.code()
        self.assertNotIn(code, self.rows()[0].text)  # hidden in the list
        done = self.reset("0712 000 001", code)
        self.assertEqual(done.data, {"username": "0712000001"})
        self.assertEqual(self.login("0712000001", "a-test-pass-123").status_code, 401)
        self.assertEqual(self.login("0712000001", "mango-blue-lion").status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old}")
        self.assertEqual(self.client.get("/api/me/").status_code, 401)
        self.client.credentials()
        self.assertEqual(self.reset("0712000001", code, "another-long-one").status_code, 400)  # once only

    def test_the_answer_never_shows_who_has_an_account(self):
        known, unknown = self.ask("p2"), self.ask("nobody")
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))
        self.assertEqual(len(self.rows()), 1)
        known, unknown = self.reset("p2", "x"), self.reset("nobody", "x")
        self.assertEqual((known.status_code, known.data), (unknown.status_code, unknown.data))

    def test_only_three_codes_an_hour_however_the_name_is_typed(self):
        for name in ("0712000001", "0712 000 001", "254712000001"):
            self.assertEqual(self.ask(name).status_code, 200)
        self.assertEqual(self.ask("712000001").status_code, 429)
        self.assertEqual([self.ask("nobody").status_code for _ in range(4)][-1], 429)

    def test_five_wrong_codes_then_a_pause(self):
        self.ask("p2")
        code = self.code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.reset("p2", wrong).status_code, 400)
        self.assertEqual(self.reset("p2", code).status_code, 429)

    def test_old_and_replaced_codes(self):
        self.ask("p2")
        first = self.code()
        self.ask("p2")
        if self.code() != first:
            self.assertEqual(self.reset("p2", first).status_code, 400)
        PasswordCode.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        self.assertEqual(self.reset("p2", self.code()).status_code, 400)

    def test_weak_password_keeps_the_code(self):
        self.ask("p2")
        code = self.code()
        self.assertIn("new_password", self.reset("p2", code, "12345678").data)
        self.assertEqual(self.reset("p2", code).status_code, 200)

    def test_admin_and_bursar_need_two_step(self):
        for user in (self.admin, self.bursar):
            self.ask(user.username)
        self.assertEqual(self.rows(), [])
        TwoStep.objects.create(user=self.admin, secret=pyotp.random_base32(), confirmed_at=timezone.now())
        self.ask("a1")
        self.assertEqual(self.reset("a1", self.code()).status_code, 200)
        self.assertTrue(self.login("a1", "mango-blue-lion").data["needs_code"])

    def test_closed_account_gets_nothing(self):
        User.objects.filter(pk=self.father.pk).update(is_active=False)
        self.ask("p2")
        self.assertEqual(self.rows(), [])

    def test_ends_a_pause_and_the_first_password(self):
        User.objects.filter(pk=self.father.pk).update(must_change_password=True)
        for _ in range(5):
            self.login("p2", "wrong")
        self.ask("p2")
        self.reset("p2", self.code())
        self.assertEqual(self.login("p2", "mango-blue-lion").status_code, 200)
        self.father.refresh_from_db()
        self.assertFalse(self.father.must_change_password)

    def test_switched_off(self):
        self.assertEqual(self.client.get("/api/forgot/").data, {"on": True, "practice": True})
        SmsSettings.objects.update_or_create(pk=1, defaults={"reset": False})
        self.assertFalse(self.client.get("/api/forgot/").data["on"])
        self.assertEqual(self.ask("p2").status_code, 400)

    def test_reset_message_cant_be_retried(self):
        self.ask("p2")
        SmsMessage.objects.update(status="failed")
        self.assertFalse(self.rows()[0].can_retry)
