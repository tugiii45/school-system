from django.core.cache import cache
from rest_framework.test import APITestCase

from .models import User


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
            "password": "office-gave-55"})
        self.assertTrue(User.objects.get(username="new1").must_change_password)
        own = self.client.patch(f"/api/users/{self.admin.id}/", {"password": "zebra-lamp-44"})
        self.assertEqual(own.status_code, 400)
