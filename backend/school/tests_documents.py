import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from PIL import Image
from rest_framework.test import APITestCase

from accounts.models import User
from fees.words import amount_in_words

from .models import School
from .pdf import Badge


def picture(kind="PNG", size=(1200, 800)):
    out = BytesIO()
    Image.new("RGB", size, "navy").save(out, kind)
    return SimpleUploadedFile("logo.x", out.getvalue())


class LogoTests(APITestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        media = override_settings(MEDIA_ROOT=folder.name)
        media.enable()
        self.addCleanup(media.disable)
        self.admin = User.objects.create_user("boss", password="a-test-pass-123", role="admin")
        self.client.force_authenticate(self.admin)

    def upload(self, file):
        return self.client.post("/api/school/logo/", {"logo": file}, format="multipart")

    def test_anyone_sees_the_name_and_logo_but_nothing_else(self):
        School.objects.update_or_create(pk=School.get().pk, defaults={"name": "Turevia Academy", "phone": "0700"})
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/brand/").data, {"name": "Turevia Academy", "logo": ""})
        self.assertEqual(self.client.get("/api/brand/logo/").status_code, 404)
        self.assertEqual(self.upload(picture()).status_code, 401)
        self.client.force_authenticate(self.admin)
        self.upload(picture())
        self.client.force_authenticate(None)
        first = self.client.get("/api/brand/").data["logo"]
        self.assertTrue(first)
        res = self.client.get("/api/brand/logo/")
        self.assertTrue(b"".join(res.streaming_content).startswith(b"\x89PNG"))
        self.client.force_authenticate(self.admin)
        self.upload(picture(size=(50, 50)))
        self.assertNotEqual(self.client.get("/api/brand/").data["logo"], first)
        # A file that went missing must not break the login page.
        School.get().logo.storage.delete(School.get().logo.name)
        self.assertEqual(self.client.get("/api/brand/").data["logo"], "")
        self.assertEqual(self.client.get("/api/brand/logo/").status_code, 404)

    def test_upload_change_and_remove(self):
        self.assertEqual(self.client.get("/api/school/logo/").status_code, 404)
        self.assertTrue(self.upload(picture("JPEG")).data["has_logo"])
        first = School.get().logo.path
        saved = Image.open(BytesIO(b"".join(self.client.get("/api/school/logo/").streaming_content)))
        self.assertEqual((saved.format, saved.size), ("PNG", (600, 400)))
        self.upload(picture())
        self.assertIsNotNone(Badge(School.get(), 50).image)
        self.assertFalse(self.client.delete("/api/school/logo/").data["has_logo"])
        self.assertFalse(School.get().logo.storage.exists(first))

    def test_wrong_files_are_refused_and_keep_the_old_logo(self):
        self.upload(picture())
        for content in (b"hello", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"\x89PNG\r\n\x1a\nbroken"):
            self.assertEqual(self.upload(SimpleUploadedFile("a.png", content)).status_code, 400)
        self.assertEqual(self.client.post("/api/school/logo/", {}).status_code, 400)
        self.assertEqual(self.client.get("/api/school/logo/").status_code, 200)

    def test_only_the_administrator(self):
        for role in ("teacher", "bursar", "parent"):
            self.client.force_authenticate(User.objects.create_user(role, role=role))
            self.assertEqual(self.upload(picture()).status_code, 403)

    def test_a_lost_file_does_not_stop_a_document(self):
        self.upload(picture())
        school = School.get()
        school.logo.storage.delete(school.logo.name)
        self.assertIsNone(Badge(school, 50).image)


class WordsTests(SimpleTestCase):
    def test_amounts_in_words(self):
        for amount, words in (
            (1, "One"), (15, "Fifteen"), (40, "Forty"), (99, "Ninety-Nine"), (100, "One Hundred"),
            (250, "Two Hundred and Fifty"), (1005, "One Thousand and Five"),
            (12500, "Twelve Thousand, Five Hundred"),
            (4861700, "Four Million, Eight Hundred and Sixty-One Thousand, Seven Hundred"),
            (250.5, "Two Hundred and Fifty and Cents Fifty"),
        ):
            self.assertEqual(amount_in_words(amount), f"Kenya Shillings {words} Only")
