from base64 import b64decode
from datetime import date
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from openpyxl import Workbook, load_workbook
from rest_framework.test import APITestCase

from accounts.models import User

from . import excel
from .enrol import clean_phone
from .models import Classroom, Guardianship, Learner, School

HEADINGS = [heading for heading, _, _ in excel.COLUMNS]
AMINA = ["1023", "Amina", "Wanjiru", "Hassan", "F", "Grade 5 East", "14/05/2016", "", "",
         "Fatuma", "Hassan", "0712345678", "fatuma@example.com", "Mother"]


def row(**changes):
    values = dict(zip([name for _, name, _ in excel.COLUMNS], AMINA + [""] * 5))
    values.update(changes)
    return list(values.values())


class AddingFamiliesTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin1", password="a-test-pass-123", role="admin")
        self.teacher = User.objects.create_user("t1", password="a-test-pass-123", role="teacher")
        self.room = Classroom.objects.create(school=School.get(), grade=5, stream="East")

    def upload(self, *rows, save=False, headings=HEADINGS):
        book = Workbook()
        for values in (headings, *rows):
            book.active.append(values)
        data = {"file": SimpleUploadedFile("a.xlsx", excel.as_bytes(book))}
        if save:
            data["save"] = "yes"
        self.client.force_authenticate(self.admin)
        return self.client.post("/api/learners/import/", data, format="multipart")

    def problems(self, *rows):
        return " ".join(p["text"] for p in self.upload(*rows).data["problems"])

    def logins(self, res):
        sheet = load_workbook(BytesIO(b64decode(res.data["logins"]))).active
        return list(sheet.iter_rows(min_row=2, values_only=True))

    def admit(self, parent, number="77"):
        self.client.force_authenticate(self.admin)
        return self.client.post("/api/learners/admit/", {
            "learner": {"admission_number": number, "first_name": "Brian", "last_name": "Otieno",
                        "gender": "M", "classroom": self.room.id},
            "parent": {"relationship": "mother", "email": "m@example.com", **parent}}, format="json")

    # --- the form

    def test_learner_and_new_parent_together(self):
        res = self.admit({"first_name": "Mary", "last_name": "Otieno", "phone": "+254 712 345 678"})
        self.assertEqual(res.status_code, 201)
        login = res.data["login"]
        self.assertEqual(login["username"], "0712345678")
        self.client.force_authenticate(None)
        answer = self.client.post("/api/login/", {"username": "0712345678", "password": login["password"]})
        self.assertEqual(answer.status_code, 200)
        # Django has replaced the quick scramble with a full-strength one.
        self.assertNotIn("$20000$", User.objects.get(username="0712345678").password)
        # Nothing opens until they choose their own password.
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {answer.data['access']}")
        self.assertEqual(self.client.get("/api/children/").status_code, 403)
        res = self.client.post("/api/me/password/", {"new_password": "zebra-lamp-44"})
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        child = self.client.get("/api/children/").data[0]
        self.assertEqual((child["full_name"], child["consent_at"]), ("Brian Otieno", None))

    def test_parent_without_an_email(self):
        res = self.admit({"first_name": "Mary", "last_name": "Otieno", "phone": "0712345678", "email": ""})
        self.assertEqual(res.status_code, 201)

    def test_second_child_uses_the_same_parent(self):
        self.admit({"first_name": "Mary", "last_name": "Otieno", "phone": "0712345678"})
        again = self.admit({"first_name": "Mary", "last_name": "Otieno", "phone": "712345678"}, "78")
        self.assertIn("Mary Otieno", str(again.data["parent"]["phone"]))
        parent = User.objects.get(role="parent")
        res = self.admit({"id": parent.id}, "78")
        self.assertIsNone(res.data["login"])
        self.assertEqual(parent.children.count(), 2)

    def test_nothing_is_saved_when_one_half_is_wrong(self):
        for parent, number in (
            ({"first_name": "Mary", "last_name": "Otieno", "phone": "12"}, "77"),
            ({"first_name": "Mary", "phone": "0712345678"}, "77"),
            ({"first_name": "Mary", "last_name": "Otieno", "phone": "0712345678"}, ""),
            ({"id": self.teacher.id}, "77"),
            ({"first_name": "Mary", "last_name": "Otieno", "phone": "0712345678", "email": "x@"}, "77"),
        ):
            self.assertEqual(self.admit(parent, number).status_code, 400)
        self.assertFalse(Learner.objects.exists() or User.objects.filter(role="parent").exists())

    def test_teacher_who_is_also_a_parent_gets_a_second_username(self):
        User.objects.create_user("0712345678", password="a-test-pass-123", role="teacher")
        res = self.admit({"first_name": "Mary", "last_name": "Otieno", "phone": "0712345678"})
        self.assertEqual(res.data["login"]["username"], "0712345678b")

    # --- the Excel file

    def test_checking_a_file_changes_nothing(self):
        res = self.upload(row(), row(admission_number="1024", first_name="Ali", classroom="g6 blue"))
        self.assertEqual(
            (res.data["learners"], res.data["new_parents"], res.data["new_classes"], res.data["logins"]),
            (2, 1, ["Grade 6 blue"], None))
        self.assertFalse(Learner.objects.exists())

    def test_saving_adds_learners_parents_and_classes(self):
        res = self.upload(
            row(),
            row(admission_number=1024.0, first_name="Ali", gender="boy", classroom="6 Blue",
                date_of_birth=date(2015, 3, 2), p1_phone=712345678,
                p2_first="Omar", p2_last="Hassan", p2_phone="+254111222333", p2_relationship="father"),
            row(admission_number="1025", first_name="Zawadi", p1_first="", p1_last="", p1_phone="", p1_email=""),
            save=True)
        self.assertEqual(res.status_code, 200)
        ali = Learner.objects.get(admission_number="1024")
        self.assertEqual((ali.gender, str(ali.classroom), ali.date_of_birth), ("M", "Grade 6 Blue", date(2015, 3, 2)))
        self.assertEqual(Learner.objects.get(admission_number="1023").classroom, self.room)
        fatuma = User.objects.get(username="0712345678")
        self.assertEqual(fatuma.email, "fatuma@example.com")
        self.assertEqual(res.data["without_email"], 1)
        self.assertEqual((fatuma.children.count(), Guardianship.objects.count()), (2, 3))
        self.assertFalse(Guardianship.objects.exclude(consent_at=None).exists())
        self.assertEqual(res.data["without_parent"], 1)
        found = {r[2]: r for r in self.logins(res)}
        self.assertIn("Ali Wanjiru Hassan (Grade 6 Blue)", found["0712345678"][1])
        self.client.force_authenticate(None)
        for username, r in found.items():
            res = self.client.post("/api/login/", {"username": username, "password": r[3]})
            self.assertEqual(res.status_code, 200)

    def test_same_file_twice_adds_nobody_twice(self):
        self.upload(row(), save=True)
        res = self.upload(row(), row(admission_number="1024", first_name="Ali"), save=True)
        self.assertEqual((res.data["already_here"], res.data["learners"], res.data["known_parents"]), (1, 1, 1))
        self.assertEqual((Learner.objects.count(), User.objects.filter(role="parent").count()), (2, 1))
        self.assertEqual(self.upload(row(), save=True).status_code, 400)

    def test_problems_name_the_row_and_nothing_is_saved(self):
        good = row(admission_number="1", p1_phone="0700000001")
        res = self.upload(good, row(gender="x"), save=True)
        self.assertEqual(res.status_code, 400)
        self.assertFalse(Learner.objects.exists())
        self.assertEqual(self.upload(good, row(gender="x")).data["problems"][0]["row"], 3)
        for changes, words in (
            ({"first_name": ""}, "First name is empty"), ({"classroom": "Upper"}, "not clear"),
            ({"classroom": "Grade 15"}, "not clear"), ({"date_of_birth": "31/02/2016"}, "not a date"),
            ({"date_of_birth": "01/01/2090"}, "can't be"), ({"p1_phone": "0201234"}, "mobile number"),
            ({"p1_last": ""}, "needs a first name"), ({"p1_email": "x@"}, "not an email"), ({"p1_relationship": "aunt"}, "Mother, Father"),
            ({"first_name": "A" * 61}, "too long"),
        ):
            self.assertIn(words, self.problems(row(**changes)), changes)
        self.assertIn("also in row 2", self.problems(row(), row(first_name="Ali")))
        self.assertIn("in row 2", self.problems(
            row(), row(admission_number="9", p1_first="Grace", p1_last="Mutua")))

    def test_a_number_or_phone_that_belongs_to_someone_else(self):
        self.upload(row(), save=True)
        self.assertIn("already belongs to Amina", self.problems(row(first_name="Joy", last_name="Mutua")))
        self.assertIn("already belongs to Fatuma", self.problems(row(admission_number="9", p1_first="Grace")))

    def test_formulas_in_names_stay_text(self):
        res = self.upload(row(p1_first="'=1+1", p1_last="X"), save=True)
        self.assertTrue(res.data["logins"])
        sheet = load_workbook(BytesIO(excel.login_list(
            [{"name": "=1+1", "children": "", "username": "0700", "password": "p"}]))).active
        self.assertEqual((sheet["A2"].value, sheet["A2"].data_type), ("=1+1", "s"))

    def test_wrong_files(self):
        self.client.force_authenticate(self.admin)
        for content in (b"hello", b"PK\x03\x04broken"):
            res = self.client.post("/api/learners/import/", {
                "file": SimpleUploadedFile("a.xlsx", content)}, format="multipart")
            self.assertIn("not an Excel file", str(res.data))
        self.assertEqual(self.client.post("/api/learners/import/", {}).status_code, 400)
        self.assertIn("Admission number", str(self.upload(["x"], headings=["Name"]).data))
        self.assertEqual(self.upload().status_code, 400)

    def test_template_can_be_filled_in_and_used(self):
        self.client.force_authenticate(self.admin)
        book = load_workbook(BytesIO(self.client.get("/api/learners/import/").content))
        for i, value in enumerate(row(), start=1):
            book["Learners"].cell(2, i, value)
        res = self.client.post("/api/learners/import/", {
            "file": SimpleUploadedFile("a.xlsx", excel.as_bytes(book))}, format="multipart")
        self.assertEqual((res.data["learners"], res.data["problems"]), (1, []))

    def test_only_the_administrator(self):
        parent = User.objects.create_user("p1", password="a-test-pass-123", role="parent")
        for user in (self.teacher, parent):
            self.client.force_authenticate(user)
            for path in ("admit", "import"):
                self.assertEqual(self.client.post(f"/api/learners/{path}/", {}).status_code, 403)
            self.assertEqual(self.client.get("/api/learners/import/").status_code, 403)


class PhoneTests(SimpleTestCase):
    def test_phones(self):
        for typed in ("0712345678", "712345678", "+254 712 345 678", "254712345678", "0712-345-678"):
            self.assertEqual(clean_phone(typed), "0712345678")
        for typed in ("", "0812345678", "07123456789", "abc"):
            self.assertEqual(clean_phone(typed), "")
