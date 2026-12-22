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
