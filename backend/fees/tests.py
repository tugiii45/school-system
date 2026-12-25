from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User
from school.models import Classroom, Guardianship, Learner, School, Term

from . import mpesa, services
from .models import Charge, Payment, StkRequest
from .stats import accounts_for, money

MPESA = {
    "MPESA_ENV": "sandbox", "MPESA_CONSUMER_KEY": "k", "MPESA_CONSUMER_SECRET": "s",
    "MPESA_SHORTCODE": "174379", "MPESA_PASSKEY": "p", "MPESA_CALLBACK_BASE": "",
    "MPESA_CALLBACK_SECRET": "a-long-secret",
}


class Answer:
    def __init__(self, data, status_code=200):
        self.data, self.status_code = data, status_code

    def json(self):
        return self.data


@override_settings(**MPESA)
class FeeTests(APITestCase):
    def setUp(self):
        cache.clear()

        def user(name, role):
            return User.objects.create_user(name, password="a-test-pass-123", role=role, phone="0712345678")

        self.admin, self.bursar, self.teacher = user("a1", "admin"), user("b1", "bursar"), user("t1", "teacher")
        self.parent, self.other_parent = user("p1", "parent"), user("p2", "parent")
        school, today = School.get(), timezone.localdate()
        self.room = Classroom.objects.create(school=school, grade=4)
        self.term = Term.objects.create(school=school, year=2026, number=3,
            start_date=today - timedelta(days=30), end_date=today + timedelta(days=30))

        def learner(number, parent):
            x = Learner.objects.create(school=school, admission_number=number, first_name=number,
                                       last_name="X", gender="F", classroom=self.room)
            Guardianship.objects.create(learner=x, parent=parent, relationship="mother")
            return x

        self.amina, self.brian = learner("ADM1", self.parent), learner("ADM2", self.other_parent)

    def call(self, user, method, path, data=None):
        self.client.force_authenticate(user)
        return getattr(self.client, method)(f"/api/fees/{path}", data, format="json")

    def balance(self, learner=None):
        learner = learner or self.amina
        return accounts_for([learner])[learner.id]["balance"]

    def bill(self, amount=10000):
        self.call(self.bursar, "post", "items/", {"term": self.term.id, "grade": 4, "name": f"Tuition {amount}", "amount": amount})
        return self.call(self.bursar, "post", "bill/", {"term": self.term.id, "grade": 4})

    def record(self, **data):
        return self.call(self.bursar, "post", "payments/", {
            "learner": self.amina.id, "amount": 1000, "method": "cash",
            "paid_on": str(timezone.localdate()), **data})

    # Billing

    def test_billing_twice_charges_once(self):
        self.assertEqual(self.bill().data["billed"], 2)
        again = self.call(self.bursar, "post", "bill/", {"term": self.term.id, "grade": 4})
        self.assertEqual(again.data["billed"], 0)
        self.assertEqual(self.balance(), 10000)
        self.bill(500)  # a new item charges only the new item
        self.assertEqual(self.balance(), 10500)

    def test_billed_items_are_locked(self):
        self.bill()
        item = self.call(self.bursar, "get", "items/").data[0]
        self.assertEqual(self.call(self.bursar, "patch", f"items/{item['id']}/", {"amount": 5}).status_code, 400)
        self.assertEqual(self.call(self.bursar, "delete", f"items/{item['id']}/").status_code, 400)
        nothing = self.call(self.bursar, "post", "bill/", {"term": self.term.id, "grade": 9})
        self.assertEqual(nothing.status_code, 400)

    def test_discount_and_extra(self):
        self.bill()
        for kind, amount in (("discount", 2500), ("extra", 300)):
            res = self.call(self.bursar, "post", f"accounts/{self.amina.id}/", {
                "term": self.term.id, "kind": kind, "name": "x", "amount": amount})
            self.assertEqual(res.status_code, 200)
        self.assertEqual(self.balance(), 7800)
        self.assertEqual(self.balance(self.brian), 10000)
        self.assertEqual(res.data["entries"][-1]["balance"], 7800)

    # Payments by hand

    def test_record_and_reverse(self):
        self.bill()
        pay = self.record(amount="1500.50").data
        self.assertEqual(self.balance(), Decimal("8499.50"))
        url = f"payments/{pay['id']}/reverse/"
        self.assertEqual(self.call(self.bursar, "post", url, {}).status_code, 400)  # needs a reason
        self.assertEqual(self.call(self.bursar, "post", url, {"reason": "Wrong amount"}).status_code, 200)
        self.assertEqual(self.balance(), 10000)
        self.assertEqual(self.call(self.bursar, "post", url, {"reason": "Again"}).status_code, 404)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(self.call(self.bursar, "delete", f"payments/{pay['id']}/").status_code, 404)

    def test_same_reference_is_refused(self):
        self.assertEqual(self.record(method="bank").status_code, 400)  # needs a reference
        self.assertEqual(self.record(method="bank", reference="slip9").status_code, 201)
        self.assertEqual(self.record(method="bank", reference=" SLIP9 ").status_code, 400)
        self.assertEqual(self.record().status_code, 201)
        self.assertEqual(self.record().status_code, 201)  # cash has no reference
        tomorrow = timezone.localdate() + timedelta(days=1)
        self.assertEqual(self.record(paid_on=str(tomorrow)).status_code, 400)
        self.assertEqual(self.record(amount=-5).status_code, 400)

    # Who can do what

    def test_only_the_bursar_changes_money(self):
        pay = self.record().data["id"]
        for user in (self.admin, self.teacher, self.parent):
            for path in ("items/", "bill/", "payments/", f"accounts/{self.amina.id}/",
                         f"payments/{pay}/assign/", f"payments/{pay}/reverse/"):
                self.assertEqual(self.call(user, "post", path, {}).status_code, 403, (user, path))
        for user, code in ((self.admin, 200), (self.bursar, 200), (self.teacher, 403), (self.parent, 403)):
            self.assertEqual(self.call(user, "get", "accounts/").status_code, code)
            self.assertEqual(self.call(user, "get", "payments/").status_code, code)

    def test_parent_sees_only_own_child(self):
        self.bill()
        mine, other = self.record().data["id"], self.record(learner=self.brian.id).data["id"]
        data = self.call(self.parent, "get", "children/").data["children"]
        self.assertEqual([(c["name"], c["balance"]) for c in data], [("ADM1 X", 9000)])
        for path, code in ((f"payments/{mine}/pdf/", 200), (f"payments/{other}/pdf/", 404),
                           (f"accounts/{self.amina.id}/pdf/", 200), (f"accounts/{self.brian.id}/pdf/", 404)):
            self.assertEqual(self.call(self.parent, "get", path).status_code, code, path)
        self.assertEqual(self.pay(learner=self.brian).status_code, 404)

    def test_every_kind_of_document_opens(self):
        self.call(self.bursar, "get", "accounts/")
        empty = self.call(self.bursar, "get", f"accounts/{self.amina.id}/pdf/")
        self.assertEqual(empty.status_code, 200)
        self.bill()
        cash = self.record().data["id"]
        self.record(amount=50000)  # paid in advance
        self.paybill(account="WRONG")
        School.objects.update(payment_details="Bank: Example <Bank>\n\nAccount: 123", motto="A & B")
        self.call(self.bursar, "post", f"payments/{cash}/reverse/", {"reason": "Wrong amount"})
        self.assertIsNotNone(Payment.objects.get(pk=cash).reversed_at)
        for payment in Payment.objects.all():
            res = self.call(self.bursar, "get", f"payments/{payment.id}/pdf/")
            self.assertEqual(res.content[:5], b"%PDF-", payment)
        for learner in (self.amina, self.brian):
            res = self.call(self.bursar, "get", f"accounts/{learner.id}/pdf/")
            self.assertEqual(res.content[:5], b"%PDF-")

    # The M-Pesa prompt

    def pay(self, user=None, learner=None, amount=500, phone="0712 345 678", answer=None):
        answer = answer or {"ResponseCode": "0", "CheckoutRequestID": f"ws_{StkRequest.objects.count()}"}
        with patch("fees.mpesa.get_token", return_value="t"), patch(
            "fees.mpesa.requests.post", return_value=Answer(answer)
        ) as self.sent:
            return self.call(user or self.parent, "post", "pay/", {
                "learner": (learner or self.amina).id, "phone": phone, "amount": amount})

    def ask(self, stk, **answer):
        with patch("fees.mpesa.get_token", return_value="t"), patch(
            "fees.mpesa.requests.post", return_value=Answer(answer)
        ):
            return self.call(self.parent, "get", f"pay/{stk}/").data

    def callback(self, stk, code="SGH7ABC", real="0", secret="a-long-secret"):
        body = {"Body": {"stkCallback": {
            "CheckoutRequestID": StkRequest.objects.get(pk=stk).checkout_id, "ResultCode": 0,
            "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": 999999},
                                          {"Name": "MpesaReceiptNumber", "Value": code}]}}}}
        self.client.force_authenticate(None)
        with patch("fees.mpesa.get_token", return_value="t"), patch(
            "fees.mpesa.requests.post", return_value=Answer({"ResultCode": real})
        ):
            return self.client.post(f"/api/fees/callback/{secret}/stk/", body, format="json")

    def paybill(self, code="SGH7ABC", amount="500.00", account="ADM1", secret="a-long-secret"):
        self.client.force_authenticate(None)
        return self.client.post(f"/api/fees/callback/{secret}/confirm/", {
            "TransID": code, "TransAmount": amount, "TransTime": timezone.localtime().strftime("%Y%m%d%H%M%S"),
            "BillRefNumber": account, "FirstName": "Wanjiku"}, format="json")

    def one_payment(self, code="SGH7ABC"):
        self.assertEqual([(p.amount, p.reference) for p in Payment.objects.all()], [(500, code)])
        self.assertEqual(self.balance(), -500)

    def test_prompt_is_sent_correctly(self):
        self.assertEqual(self.pay().status_code, 201)
        sent = self.sent.call_args.kwargs["json"]
        self.assertEqual((sent["PartyA"], sent["Amount"], sent["AccountReference"]), ("254712345678", 500, "ADM1"))
        self.assertTrue(sent["CallBackURL"].startswith("https://not-online-yet.invalid/"))
        self.assertNotIn("a-long-secret", sent["CallBackURL"])
        self.assertEqual(self.balance(), 0)  # nothing counts until it is confirmed

    def test_prompt_limits(self):
        for bad in ({"amount": 0}, {"amount": 250001}, {"phone": "0812345678"}, {"phone": "12"}):
            self.assertEqual(self.pay(**bad).status_code, 400, bad)
        res = self.pay(answer={"errorCode": "400.002.02", "errorMessage": "Bad Request"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.pay().status_code, 201)
        self.assertEqual(self.pay().status_code, 400)  # one at a time
        with override_settings(MPESA_PASSKEY=""):
            self.assertFalse(self.call(self.parent, "get", "children/").data["mpesa_ready"])

    def test_waiting_cancelled_and_paid(self):
        stk = self.pay().data["id"]
        self.assertEqual(self.ask(stk, errorCode="500.001.1001")["status"], "pending")
        self.assertEqual(self.ask(stk, ResultCode="4999")["status"], "pending")
        cancelled = self.ask(stk, ResultCode="1032")
        self.assertEqual((cancelled["status"], self.balance()), ("failed", 0))
        StkRequest.objects.update(status="pending")
        for _ in range(3):
            self.assertEqual(self.ask(stk, ResultCode="0")["status"], "paid")
        self.one_payment(code="")

    def test_other_parent_cannot_watch_my_prompt(self):
        stk = self.pay().data["id"]
        self.assertEqual(self.call(self.other_parent, "get", f"pay/{stk}/").status_code, 404)

    def test_faked_callback_is_not_believed(self):
        stk = self.pay().data["id"]
        self.assertEqual(self.callback(stk, secret="guess").status_code, 404)
        self.callback(stk, real="1032")  # says paid, but Safaricom says cancelled
        self.assertEqual((Payment.objects.count(), self.balance()), (0, 0))
        with override_settings(MPESA_CALLBACK_SECRET=""):
            self.assertEqual(self.callback(stk, secret="x").status_code, 404)

    # One payment, reported in every possible order, must be counted once.

    def test_every_order_gives_one_payment(self):
        reports = {
            "ask": lambda stk: self.ask(stk, ResultCode="0"),
            "callback": self.callback,
            "paybill": lambda stk: self.paybill(),
        }
        from itertools import permutations

        for order in permutations(reports):
            with self.subTest(order=order):
                with transaction.atomic():
                    stk = self.pay().data["id"]
                    for name in (*order, *order):  # and each of them twice
                        reports[name](stk)
                    self.one_payment()
                    transaction.set_rollback(True)

    def test_two_separate_payments_of_the_same_amount_both_count(self):
        for code in ("CODE1", "CODE2"):
            self.paybill(code=code)
        self.assertEqual(self.balance(), -1000)
        stk = self.pay().data["id"]
        self.callback(stk, code="CODE3")
        self.assertEqual(self.balance(), -1500)

    def test_database_refuses_a_double(self):
        self.paybill()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Payment.objects.create(amount=1, method="mpesa", reference="SGH7ABC", paid_at=timezone.now())

    # The Paybill

    def test_paybill_matches_by_admission_number(self):
        self.paybill(account=" adm 1 ")
        self.assertEqual(Payment.objects.get().learner, self.amina)
        self.assertEqual(self.paybill(secret="guess").status_code, 404)

    def test_old_payments_can_still_be_found(self):
        self.paybill(account="WRONG")
        Payment.objects.update(paid_at="2020-01-01T08:00:00Z")
        old = Payment.objects.get()
        with patch("fees.views.NEWEST", 1):
            self.paybill(account=self.amina.admission_number, code="NEWER1")
            self.assertEqual(len(self.call(self.bursar, "get", "payments/").data), 1)
            for words in ("wrong", old.reference.lower(), old.receipt_number):
                found = self.call(self.bursar, "get", f"payments/?search={words}").data
                self.assertEqual([p["id"] for p in found], [old.id], words)
            self.assertEqual(self.call(self.bursar, "get", "payments/?search=rct").data, [])
            self.assertEqual(len(self.call(self.bursar, "get", "payments/?unmatched=1").data), 1)

    def test_unmatched_payment_is_given_to_a_learner_and_moved(self):
        self.paybill(account="WRONG")
        pay = self.call(self.bursar, "get", "payments/?unmatched=1").data[0]
        self.assertEqual((pay["learner"], pay["account_typed"]), (None, "WRONG"))
        url = f"payments/{pay['id']}/assign/"
        self.assertEqual(self.call(self.bursar, "post", url, {"learner": self.brian.id}).status_code, 200)
        self.assertEqual(self.balance(self.brian), -500)
        self.assertEqual(self.call(self.bursar, "post", url, {"learner": self.amina.id}).status_code, 400)
        self.call(self.bursar, "post", url, {"learner": self.amina.id, "reason": "Wrong child"})
        self.assertEqual((self.balance(), self.balance(self.brian)), (-500, 0))
        self.assertEqual(Payment.objects.get().log.count(), 3)

    def test_nonsense_from_outside_does_no_harm(self):
        for amount in ("abc", "NaN", "-5", "0", None):
            self.assertEqual(self.paybill(amount=amount).status_code, 200)
        self.client.force_authenticate(None)
        for body in ({}, {"Body": None}, {"Body": {"stkCallback": {"CheckoutRequestID": "none"}}}, []):
            for kind in ("stk", "confirm", "validate"):
                res = self.client.post(f"/api/fees/callback/a-long-secret/{kind}/", body, format="json")
                self.assertEqual(res.status_code, 200)
        self.assertEqual(Payment.objects.count(), 0)

    # Going live

    def test_test_money_disappears_when_the_site_goes_live(self):
        self.paybill()
        self.record(amount=200)
        self.assertEqual(self.balance(), -700)
        with override_settings(MPESA_ENV="production"):
            self.assertEqual(self.balance(), -200)

    def test_expired_token_is_renewed(self):
        answers = [Answer({}, 401), Answer({"ResultCode": "0"})]
        with patch("fees.mpesa.get_token", side_effect=["old", "new"]) as token, patch(
            "fees.mpesa.requests.post", side_effect=answers
        ):
            self.assertEqual(mpesa.ask_status("x")[0], "paid")
        self.assertEqual(token.call_count, 2)

    # Dashboard

    def test_dashboards(self):
        def summary(user):
            self.client.force_authenticate(user)
            return self.client.get("/api/summary/").data

        self.assertEqual(summary(self.admin)["fees_collected"]["value"], "–")
        self.bill()
        services.record_payment(self.bursar, learner=self.amina, amount=15000, method="cash", paid_at=timezone.now())
        self.paybill(account="WRONG")
        data = summary(self.bursar)
        self.assertEqual(
            [data[k]["value"] for k in ("collected", "outstanding", "payments_today", "unmatched", "in_arrears")],
            ["KES 15,500", "KES 10,000", "2", "1", "1"])
        self.assertEqual([p["percent"] for p in data["performance"]], [50, 0, 0, 50])
        self.assertEqual(summary(self.admin)["fees_collected"]["value"], "50%")
        self.assertEqual(summary(self.parent)["fee_balance"], {"value": "KES 5,000", "note": "Paid in advance"})
        self.assertEqual(summary(self.other_parent)["fee_balance"], {"value": "KES 10,000", "note": "To pay"})
        self.assertNotIn("collected", summary(self.teacher))
        # Every role gets all of its own figures, and none of another's.
        self.assertLessEqual({"due", "streak", "badges", "attendance", "average"}, set(summary(self.parent)))
        self.assertFalse({"due", "streak", "badges", "fee_balance"} & set(data))

    def test_money_format(self):
        self.assertEqual([money(Decimal(x)) for x in ("1234.5", "1000", "-20")], ["KES 1,234.50", "KES 1,000", "-KES 20"])
        self.assertEqual(Charge.objects.count(), 0)
