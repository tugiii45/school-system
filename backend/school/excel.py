"""Adds many learners and their parents from one Excel file.

read() checks the whole file and changes nothing. save() adds everything, or nothing at all.
"""

import re
import zipfile
from datetime import date, datetime
from io import BytesIO

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from rest_framework.exceptions import ValidationError

from accounts.models import User

from .enrol import clean_phone, new_parent, parents_by_phone, same_name, usernames
from .models import Classroom, Guardianship, Learner, School

MAX_ROWS = 3000
MAX_BYTES = 5 * 1024 * 1024

# (heading, our name for it, must it be filled in?)
COLUMNS = [
    ("Admission number", "admission_number", True),
    ("First name", "first_name", True),
    ("Middle name", "middle_name", False),
    ("Last name", "last_name", True),
    ("Gender", "gender", True),
    ("Class", "classroom", True),
    ("Date of birth", "date_of_birth", False),
    ("KEMIS number", "kemis_number", False),
    ("Admitted on", "admitted_on", False),
    ("Parent 1 first name", "p1_first", False),
    ("Parent 1 last name", "p1_last", False),
    ("Parent 1 phone", "p1_phone", False),
    ("Parent 1 email", "p1_email", False),
    ("Parent 1 relationship", "p1_relationship", False),
    ("Parent 2 first name", "p2_first", False),
    ("Parent 2 last name", "p2_last", False),
    ("Parent 2 phone", "p2_phone", False),
    ("Parent 2 email", "p2_email", False),
    ("Parent 2 relationship", "p2_relationship", False),
]
GENDERS = {"f": "F", "female": "F", "girl": "F", "m": "M", "male": "M", "boy": "M"}
GRADES = {re.sub(r"\W", "", label).lower(): number for number, label in Classroom.Grade.choices}


def simple(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def as_text(value):
    """Excel turns 1023 into a number, sometimes 1023.0."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def as_date(value):
    """An Excel date, or text such as 14/05/2016 (day first) or 2016-05-14."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    for pattern in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(as_text(value), pattern).date()
        except ValueError:
            pass
    return None


def as_class(text):
    """Grade 5 East, G5 East and 5 east all become (5, "East")."""
    match = re.fullmatch(r"(pp\s*[12]|(?:grade|g)?\s*\d{1,2})\b\s*(.*)", text, re.IGNORECASE)
    if not match:
        return None
    grade = simple(match[1])
    if not grade.startswith("pp"):
        grade = f"grade{int(re.sub(r'[^0-9]', '', grade))}"
    return (GRADES[grade], match[2].strip()) if grade in GRADES else None


# --- the empty file for the school to fill in


def template():
    book = Workbook()
    sheet = book.active
    sheet.title = "Learners"
    sheet.append([heading for heading, _, _ in COLUMNS])
    for i, (heading, name, needed) in enumerate(COLUMNS, start=1):
        cell, letter = sheet.cell(1, i), get_column_letter(i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1D63E0" if needed else "5B7BB5")
        sheet.column_dimensions[letter].width = max(14, len(heading) + 3)
        # As text, so that Excel keeps the 0 at the start of a phone number.
        look = "DD/MM/YYYY" if name in ("date_of_birth", "admitted_on") else "@"
        for row in range(2, 502):
            sheet.cell(row, i).number_format = look
    sheet.freeze_panes = "A2"

    guide = book.create_sheet("How to fill")
    guide.column_dimensions["A"].width = 100
    for line in (
        "How to fill in the Learners sheet",
        "1. Use one row for each learner. Don't change the headings.",
        "2. The dark blue columns must be filled in. The others can stay empty.",
        "3. Gender: F or M. Dates: day/month/year, for example 14/05/2016.",
        "4. Class: write the grade and the stream, for example Grade 5 East or PP1 West.",
        "5. A parent needs a first name, a last name and a phone number. Add their email if they have one.",
        "6. Relationship: Mother, Father or Guardian.",
        "7. Brothers and sisters: write the same parent name and phone number on each child's row. "
        "The parent gets one login for all of them.",
        "8. Delete this file when you are done. It holds personal details.",
        "",
        "Example: 1023 | Amina | Wanjiru | Hassan | F | Grade 5 East | 14/05/2016 | | | Fatuma | Hassan | 0700000000 | fatuma@example.com | Mother",
    ):
        guide.append([line])
    guide["A1"].font = Font(bold=True, size=14)

    for names, choices in ((("gender",), "F,M"), (("p1_relationship", "p2_relationship"), "Mother,Father,Guardian")):
        rule = DataValidation(type="list", formula1=f'"{choices}"', allow_blank=True)
        sheet.add_data_validation(rule)
        for i, (_, name, _) in enumerate(COLUMNS, start=1):
            if name in names:
                rule.add(f"{get_column_letter(i)}2:{get_column_letter(i)}{MAX_ROWS + 1}")
    return as_bytes(book)


def login_list(logins):
    """The new parents' first passwords, for the office to hand out."""
    book = Workbook()
    sheet = book.active
    sheet.title = "Parent logins"
    headings = ("Parent", "Children", "Username", "First password")
    for i, (heading, width) in enumerate(zip(headings, (28, 44, 18, 18)), start=1):
        sheet.cell(1, i, heading).font = Font(bold=True)
        sheet.column_dimensions[get_column_letter(i)].width = width
    for r, x in enumerate(logins, start=2):
        for i, name in enumerate(("name", "children", "username", "password"), start=1):
            cell = sheet.cell(r, i, x[name])
            cell.data_type = "s"  # always text, so a name can never run as a formula
            cell.number_format = "@"
    return as_bytes(book)


def as_bytes(book):
    out = BytesIO()
    book.save(out)
    return out.getvalue()


# --- reading a filled-in file


def rows_of(file):
    """Yields (row number, {our name: value}) for every row that is not empty."""
    if file.size > MAX_BYTES:
        raise ValidationError("This file is too big. The limit is 5 MB.")
    wrong = ValidationError("This is not an Excel file. In Excel, save it as Excel Workbook (.xlsx).")
    try:
        with zipfile.ZipFile(file) as parts:  # an .xlsx is a zip file
            if sum(part.file_size for part in parts.infolist()) > 20 * MAX_BYTES:
                raise ValidationError("This file is too big.")
        file.seek(0)
        book = load_workbook(file, read_only=True, data_only=True)
        sheet = book["Learners"] if "Learners" in book.sheetnames else book.worksheets[0]
        table = [
            row for row in enumerate(
                sheet.iter_rows(max_row=MAX_ROWS + 2, max_col=40, values_only=True), start=1)
            if any(as_text(v) for v in row[1])
        ]
        book.close()
    except ValidationError:
        raise
    except Exception:  # a broken file can fail in many ways
        raise wrong
    if not table:
        raise ValidationError("This file is empty.")

    headings = [simple(v) for v in table[0][1]]
    places = {name: headings.index(simple(h)) for h, name, _ in COLUMNS if simple(h) in headings}
    missing = [h for h, name, needed in COLUMNS if needed and name not in places]
    if missing:
        raise ValidationError(
            f"These headings are missing from the first row: {', '.join(missing)}. Use our template.")
    if len(table) == 1:
        raise ValidationError("There are no learners under the headings yet.")
    if table[-1][0] > MAX_ROWS + 1:
        raise ValidationError(f"One file can have {MAX_ROWS} rows. Split it into smaller files.")
    return [(n, {name: row[i] for name, i in places.items()}) for n, row in table[1:]]


class Import:
    """Everything one file would change. Nothing is saved until save()."""

    def __init__(self, file):
        self.problems = []  # {"row", "text"}
        self.learners = []  # (unsaved learner, class key, [(parent key, relationship)])
        self.parents = {}  # phone: {"name", "first", "last", "row", "user"}
        self.new_classes = {}  # (grade, small stream): (grade, stream)
        self.already_here = 0
        self.without_parent = 0
        self.school = School.get()
        self.classes = {(c.grade, c.stream.lower()): c for c in Classroom.objects.all()}
        self.known = {x.admission_number.lower(): x for x in Learner.objects.all()}
        self.accounts = parents_by_phone()
        self.seen = {}  # admission number: row
        for number, row in rows_of(file):
            self.read_row(number, row)

    def problem(self, row, text):
        self.problems.append({"row": row, "text": text})

    def read_row(self, number, row):
        before = len(self.problems)
        text = {name: as_text(value) for name, value in row.items()}
        for heading, name, needed in COLUMNS:
            if needed and not text.get(name):
                self.problem(number, f"{heading} is empty.")
        for name in ("admission_number", "first_name", "middle_name", "last_name", "kemis_number"):
            longest = Learner._meta.get_field(name).max_length
            if len(text.get(name, "")) > longest:
                self.problem(number, f"{name.replace('_', ' ').capitalize()} is too long.")

        admission = text.get("admission_number", "")
        if admission:
            first_row = self.seen.setdefault(admission.lower(), number)
            if first_row != number:
                self.problem(number, f"Admission number {admission} is also in row {first_row}.")
        gender = GENDERS.get(text.get("gender", "").lower())
        if text.get("gender") and not gender:
            self.problem(number, f'Gender must be F or M, not "{text["gender"]}".')
        room = as_class(text.get("classroom", ""))
        if text.get("classroom") and (not room or len(room[1]) > 30):
            self.problem(number, f'Class "{text["classroom"]}" is not clear. Write it like Grade 5 East.')
        dates = {}
        for name, label in (("date_of_birth", "Date of birth"), ("admitted_on", "Admitted on")):
            if text.get(name):
                dates[name] = as_date(row[name])
                if not dates[name]:
                    self.problem(number, f'{label} "{text[name]}" is not a date. Write it like 14/05/2016.')
                elif not 1990 <= dates[name].year or dates[name] > timezone.localdate():
                    self.problem(number, f"{label} can't be {dates[name]:%d/%m/%Y}.")

        name = " ".join(n for n in (text.get("first_name"), text.get("middle_name"), text.get("last_name")) if n)
        known = self.known.get(admission.lower())
        if known and len(self.problems) == before:
            short = f"{text['first_name']} {text['last_name']}"
            if same_name(known.full_name, name) or same_name(
                f"{known.first_name} {known.last_name}", short
            ):
                self.already_here += 1
            else:
                self.problem(number, f"Admission number {admission} already belongs to {known.full_name}.")
            return

        links = [x for x in (self.read_parent(number, text, "p1"), self.read_parent(number, text, "p2")) if x]
        if len(links) == 2 and links[0][0] == links[1][0]:
            self.problem(number, "Parent 1 and Parent 2 have the same phone number.")
        if len(self.problems) > before:
            return
        self.without_parent += not links
        key = (room[0], room[1].lower())
        if key not in self.classes:
            self.new_classes.setdefault(key, room)
        self.learners.append((
            Learner(
                school=self.school, admission_number=admission, gender=gender,
                first_name=text["first_name"], middle_name=text.get("middle_name", ""),
                last_name=text["last_name"], kemis_number=text.get("kemis_number", ""),
                date_of_birth=dates.get("date_of_birth"),
                admitted_on=dates.get("admitted_on") or timezone.localdate(),
            ), key, links,
        ))

    def read_parent(self, number, text, which):
        """Returns (phone, relationship), or None when there is no parent here."""
        label = f"Parent {which[1]}"
        first, last, typed, email, relationship = (
            text.get(f"{which}_{part}", "") for part in ("first", "last", "phone", "email", "relationship"))
        if not (first or last or typed or email):
            return None
        phone = clean_phone(typed)
        if not first or not last or not typed:
            self.problem(number, f"{label} needs a first name, a last name and a phone number.")
            return None
        if not phone:
            self.problem(number, f'{label}: "{typed}" is not a Kenyan mobile number.')
            return None
        if len(first) > 150 or len(last) > 150:
            self.problem(number, f"{label}'s name is too long.")
            return None
        if email:
            try:
                validate_email(email)
            except DjangoValidationError:
                self.problem(number, f'{label}: "{email}" is not an email address.')
                return None
        relationship = relationship.lower() or "guardian"
        if relationship not in Guardianship.Relationship.values:
            self.problem(number, f"{label}'s relationship must be Mother, Father or Guardian.")
            return None

        name = f"{first} {last}"
        parent = self.parents.get(phone)
        if parent:
            if not same_name(parent["name"], name):
                self.problem(
                    number, f"{phone} belongs to {parent['name']} in row {parent['row']}, but to {name} here.")
            parent["email"] = parent["email"] or email
            return phone, relationship
        accounts = self.accounts.get(phone, [])
        user = next((u for u in accounts if same_name(u.get_full_name(), name)), None)
        if accounts and not user:
            self.problem(number, f"{phone} already belongs to {accounts[0].get_full_name()}, not {name}.")
        elif user and not user.is_active:
            self.problem(number, f"{name}'s account is switched off. Switch it on first, in Staff & Parents.")
        self.parents[phone] = {"name": name, "first": first, "last": last, "email": email, "row": number, "user": user}
        return phone, relationship

    def summary(self):
        used = {phone for _, _, links in self.learners for phone, _ in links}
        new = sum(1 for phone in used if not self.parents[phone]["user"])
        return {
            "learners": len(self.learners),
            "new_parents": new,
            "known_parents": len(used) - new,
            "without_parent": self.without_parent,
            "without_email": sum(
                1 for phone in used if not self.parents[phone]["user"] and not self.parents[phone]["email"]),
            "already_here": self.already_here,
            "new_classes": [
                f"{Classroom.Grade(grade).label} {stream}".strip()
                for grade, stream in sorted(self.new_classes.values())],
            "problem_count": len(self.problems),
            "problems": self.problems[:100],
        }

    @transaction.atomic
    def save(self):
        """Adds everything and returns the new parents' logins."""
        for key, (grade, stream) in self.new_classes.items():
            self.classes[key] = Classroom.objects.create(school=self.school, grade=grade, stream=stream)
        taken, logins, new = usernames(), {}, []
        for _, _, links in self.learners:
            for phone, _ in links:
                parent = self.parents[phone]
                if not parent["user"]:
                    parent["user"], password = new_parent(
                        parent["first"], parent["last"], phone, taken, parent["email"])
                    new.append(parent["user"])
                    logins[phone] = {
                        "name": parent["name"], "children": [],
                        "username": parent["user"].username, "password": password}
        User.objects.bulk_create(new)
        for learner, key, _ in self.learners:
            learner.classroom = self.classes[key]
        Learner.objects.bulk_create([learner for learner, _, _ in self.learners])
        Guardianship.objects.bulk_create([
            Guardianship(learner=learner, parent=self.parents[phone]["user"], relationship=relationship)
            for learner, _, links in self.learners for phone, relationship in links])
        for learner, _, links in self.learners:
            for phone, _ in links:
                if phone in logins:
                    logins[phone]["children"].append(f"{learner.full_name} ({learner.classroom})")
        return [{**x, "children": ", ".join(x["children"])} for x in logins.values()]
