from datetime import timedelta
from unittest.mock import patch

import pyotp
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from .models import LoginTry, RecoveryCode, TwoStep, User
from .qr import qr_path


class LoginTests(APITestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="teacher1", password="a-test-pass-123", role=User.Role.TEACHER
        )

    def test_me_needs_login(self):
        self.assertEqual(self.client.get("/api/me/").status_code, 401)

    def test_wrong_password_is_rejected(self):
        res = self.client.post("/api/login/", {"username": "teacher1", "password": "wrong"})
        self.assertEqual(res.status_code, 401)

    def test_login_then_me_returns_own_role(self):
        res = self.client.post(
            "/api/login/", {"username": "teacher1", "password": "a-test-pass-123"}
        )
        self.assertEqual(res.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        me = self.client.get("/api/me/")
        self.assertEqual(me.data["username"], "teacher1")
        self.assertEqual(me.data["role"], "teacher")
        self.assertNotIn("password", me.data)


class PasswordTests(APITestCase):
    def setUp(self):
        cache.clear()  # forget the tries of other tests
        self.admin = User.objects.create_user("boss", password="a-test-pass-123", role="admin")
        self.parent = User.objects.create_user("mary", password="a-test-pass-123", role="parent")

    def login(self, password, username="mary"):
        self.client.credentials()
        res = self.client.post("/api/login/", {"username": username, "password": password})
        if res.status_code == 200:
            self.use(res.data)
        return res

    def use(self, tokens):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    def change(self, new, current=None):
        data = {"new_password": new, **({"current_password": current} if current else {})}
        return self.client.post("/api/me/password/", data)

    def test_change_logs_out_other_devices_only(self):
        lost_phone = self.login("a-test-pass-123").data
        self.login("a-test-pass-123")
        res = self.change("zebra-lamp-44", "a-test-pass-123")
        self.assertEqual(res.status_code, 200)
        self.use(res.data)
        self.assertEqual(self.client.get("/api/me/").status_code, 200)
        self.use(lost_phone)
        self.assertEqual(self.client.get("/api/me/").status_code, 401)
        self.client.credentials()
        renewed = self.client.post("/api/refresh/", {"refresh": lost_phone["refresh"]})
        if renewed.status_code == 200:
            self.use(renewed.data)
            self.assertEqual(self.client.get("/api/me/").status_code, 401)
        self.assertEqual(self.login("a-test-pass-123").status_code, 401)
        self.assertEqual(self.login("zebra-lamp-44").status_code, 200)

    def test_bad_changes_are_refused(self):
        self.assertEqual(self.change("zebra-lamp-44").status_code, 401)
        self.login("a-test-pass-123")
        for new, current in (
            ("zebra-lamp-44", None), ("zebra-lamp-44", "wrong"), ("a-test-pass-123", "a-test-pass-123"),
            ("password", "a-test-pass-123"), ("4821903756", "a-test-pass-123"), ("ab1", "a-test-pass-123"),
        ):
            self.assertEqual(self.change(new, current).status_code, 400, new)
        self.assertEqual(self.login("a-test-pass-123").status_code, 200)

    def test_guessing_is_stopped(self):
        self.login("a-test-pass-123")
        codes = [self.change("zebra-lamp-44", f"guess{i}").status_code for i in range(11)]
        self.assertEqual((codes[9], codes[10]), (400, 429))

    def test_password_from_the_office_works_only_once(self):
        self.login("a-test-pass-123", "boss")
        res = self.client.patch(f"/api/users/{self.parent.id}/", {"password": "office-gave-55"})
        self.assertEqual(res.status_code, 200)
        self.login("office-gave-55")
        self.assertTrue(self.client.get("/api/me/").data["must_change_password"])
        self.assertIn("own password", str(self.client.get("/api/summary/").data))
        self.assertEqual(self.change("office-gave-55").status_code, 400)
        self.use(self.change("zebra-lamp-44").data)
        self.assertFalse(self.client.get("/api/me/").data["must_change_password"])
        self.assertEqual(self.client.get("/api/summary/").status_code, 200)
        # From now on the old password is needed again.
        self.assertEqual(self.change("lamp-zebra-77").status_code, 400)

    def test_new_accounts_must_choose_a_password(self):
        self.login("a-test-pass-123", "boss")
        self.client.post("/api/users/", {
            "username": "new1", "first_name": "A", "last_name": "B", "role": "teacher",
            "email": "new1@example.com", "password": "office-gave-55"})
        self.assertTrue(User.objects.get(username="new1").must_change_password)
        own = self.client.patch(f"/api/users/{self.admin.id}/", {"password": "zebra-lamp-44"})
        self.assertEqual(own.status_code, 400)


class LoginLimitTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user("boss", password="a-test-pass-123", role="admin")
        self.parent = User.objects.create_user("mary", password="a-test-pass-123", role="parent")

    def login(self, password, username="mary"):
        return self.client.post("/api/login/", {"username": username, "password": password})

    def test_five_wrong_tries_pause_the_account(self):
        texts = [str(self.login("wrong", "Mary" if i % 2 else "mary").data["detail"]) for i in range(5)]
        self.assertEqual(texts[0], "Wrong username or password.")
        self.assertIn("2 tries left", texts[2])
        self.assertIn("Wait 15 minutes", texts[4])
        # Even the right password has to wait now, but other people don't.
        self.assertEqual(self.login("a-test-pass-123").status_code, 429)
        self.assertEqual(self.login("a-test-pass-123", "boss").status_code, 200)
        LoginTry.objects.update(started_at=timezone.now() - timedelta(minutes=16))
        self.assertEqual(self.login("a-test-pass-123").status_code, 200)

    def test_right_password_starts_the_count_again(self):
        for _ in range(3):
            for _ in range(4):
                self.login("wrong")
            self.assertEqual(self.login("a-test-pass-123").status_code, 200)
        self.assertFalse(LoginTry.objects.exists())

    def test_unknown_names_look_the_same(self):
        known = [self.login("wrong").data for _ in range(6)]
        unknown = [self.login("wrong", "nobody").data for _ in range(6)]
        self.assertEqual(known, unknown)

    def test_new_password_from_the_office_ends_the_pause(self):
        for _ in range(5):
            self.login("wrong")
        self.client.force_authenticate(self.admin)
        self.client.patch(f"/api/users/{self.parent.id}/", {"password": "office-gave-55"})
        self.client.force_authenticate(None)
        self.assertEqual(self.login("office-gave-55").status_code, 200)

    def test_django_admin_page_has_the_same_limit(self):
        User.objects.create_superuser("root", password="a-test-pass-123", role="admin")
        for _ in range(5):
            self.client.post("/admin/login/", {"username": "root", "password": "wrong"})
        page = self.client.post("/admin/login/", {"username": "root", "password": "a-test-pass-123"})
        self.assertContains(page, "Too many wrong tries")
        LoginTry.objects.all().delete()
        done = self.client.post("/admin/login/", {
            "username": "root", "password": "a-test-pass-123", "next": "/admin/"})
        self.assertEqual(done.status_code, 302)


class TwoStepTests(APITestCase):
    def setUp(self):
        self.now = timezone.now()
        clock = patch("accounts.models.timezone.now", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.admin = User.objects.create_user("boss", password="a-test-pass-123", role="admin")
        self.mary = User.objects.create_user(
            "mary", password="a-test-pass-123", role="parent", email="mary@example.com")

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def post(self, what, **data):
        return self.as_user(User.objects.get(username="mary")).post(f"/api/me/two-step/{what}/", data)

    def code(self):
        """The next code that her phone would show."""
        self.now += timedelta(seconds=30)
        return pyotp.TOTP(TwoStep.objects.get(user=self.mary).secret).at(self.now)

    def login(self, code=None, password="a-test-pass-123"):
        self.client.force_authenticate(None)
        data = {"username": "mary", "password": password, **({"code": code} if code else {})}
        return self.client.post("/api/login/", data)

    def turn_on(self):
        self.post("start", password="a-test-pass-123")
        return self.post("confirm", code=self.code()).data["codes"]

    def test_turning_it_on(self):
        self.assertEqual(self.post("start", password="wrong").status_code, 400)
        start = self.post("start", password="a-test-pass-123").data
        self.assertIn("mary%40example.com", start["address"])
        self.assertEqual(self.login().status_code, 200)  # not on before the first code
        self.assertEqual(self.post("confirm", code="000000").status_code, 400)
        self.assertEqual(len(self.post("confirm", code=self.code()).data["codes"]), 8)
        state = self.as_user(self.mary).get("/api/me/two-step/").data
        self.assertEqual(state, {"is_on": True, "codes_left": 8})
        # It can't be quietly replaced with another phone.
        self.assertEqual(self.post("start", password="a-test-pass-123").status_code, 400)

    def test_login_needs_the_code(self):
        self.turn_on()
        res = self.login()
        self.assertEqual((res.status_code, res.data["needs_code"]), (401, True))
        self.assertNotIn("access", res.data)
        self.assertFalse(self.login(password="wrong").data["needs_code"])
        self.assertEqual(self.login("123").status_code, 401)
        code = self.code()
        self.assertEqual(self.login(f"{code[:3]} {code[3:]}").status_code, 200)
        self.assertEqual(self.login(code).status_code, 401)  # used already
        old = self.code()
        self.now += timedelta(minutes=2)
        self.assertEqual(self.login(old).status_code, 401)

    def test_guessing_codes_pauses_even_with_the_right_password(self):
        self.turn_on()
        for _ in range(5):
            self.login()  # asking for the code page doesn't reset the count
            res = self.login("12345x")
        self.assertIn("60 minutes", res.data["detail"])
        self.assertEqual(self.login(self.code()).status_code, 429)

    def test_recovery_codes_work_once(self):
        codes = self.turn_on()
        self.assertFalse(RecoveryCode.objects.filter(hash=codes[0]).exists())
        self.assertEqual(self.login(codes[0].upper()).status_code, 200)
        self.assertEqual(self.login(codes[0]).status_code, 401)
        new = self.post("codes", password="a-test-pass-123", code=self.code()).data["codes"]
        self.assertEqual(self.login(codes[1]).status_code, 401)
        self.assertEqual(self.login(new[1]).status_code, 200)

    def test_turning_it_off_needs_both(self):
        self.turn_on()
        self.assertEqual(self.post("off", password="wrong", code=self.code()).status_code, 400)
        self.assertEqual(self.post("off", password="a-test-pass-123").status_code, 400)
        self.assertEqual(self.post("off", password="a-test-pass-123", code=self.code()).status_code, 200)
        self.assertEqual(self.login().status_code, 200)

    def test_only_the_office_can_turn_it_off_for_someone(self):
        self.turn_on()
        path = f"/api/users/{self.mary.id}/two-step-off/"
        teacher = User.objects.create_user("t1", password="a-test-pass-123", role="teacher")
        self.assertEqual(self.as_user(teacher).post(path).status_code, 403)
        self.assertFalse(self.as_user(self.admin).post(path).data["two_step"])
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.as_user(self.admin).post(f"/api/users/{self.admin.id}/two-step-off/").status_code, 400)
        root = User.objects.create_superuser("root", password="a-test-pass-123", role="admin")
        self.assertEqual(self.as_user(self.admin).post(f"/api/users/{root.id}/two-step-off/").status_code, 400)

    def test_django_admin_page_needs_the_code(self):
        self.mary.is_staff = self.mary.is_superuser = True
        self.mary.save()
        self.turn_on()
        self.client.force_authenticate(None)
        data = {"username": "mary", "password": "a-test-pass-123", "next": "/admin/"}
        self.assertContains(self.client.post("/admin/login/", data), "authenticator app")
        self.assertEqual(self.client.post("/admin/login/", {**data, "code": self.code()}).status_code, 302)

    def test_it_works_without_an_email(self):
        data = {
            "username": "n1", "first_name": "A", "last_name": "B", "role": "teacher",
            "password": "zebra-lamp-44", "email": "",
        }
        self.assertEqual(self.as_user(self.admin).post("/api/users/", data).status_code, 201)
        User.objects.filter(pk=self.mary.pk).update(email="")
        self.assertIn(":mary?", self.post("start", password="a-test-pass-123").data["address"])
        self.assertEqual(self.post("confirm", code=self.code()).status_code, 200)

    def test_qr_code_has_its_three_corner_squares(self):
        qr = qr_path("otpauth://totp/x")
        last = qr["size"] - 7
        for corner in ("M0 0h", f"M{last} 0h", f"M0 {last}h"):
            self.assertIn(corner, qr["path"])
