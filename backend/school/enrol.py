"""New parents: finding one who is already here, or making a new account."""

import re
import secrets

from django.contrib.auth.hashers import PBKDF2PasswordHasher

from accounts.models import User

# No 0/o, 1/l/i: they are easy to mix up on paper.
LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"


def clean_phone(text):
    """0712 345 678, 712345678 and +254 712 345 678 all become 0712345678. Wrong ones become ""."""
    digits = re.sub(r"[\s().-]", "", str(text)).removeprefix("+")
    match = re.fullmatch(r"(?:254|0)?([17]\d{8})", digits)
    return f"0{match[1]}" if match else ""


def same_name(a, b):
    """Grace Wanjiku and WANJIKU Grace are the same person."""
    return sorted(a.lower().split()) == sorted(b.lower().split())


def parents_by_phone():
    """{phone: [parents]} for every parent account that has a phone number."""
    found = {}
    for user in User.objects.filter(role="parent").exclude(phone=""):
        found.setdefault(clean_phone(user.phone), []).append(user)
    found.pop("", None)
    return found


def new_parent(first_name, last_name, phone, taken, email=""):
    """An unsaved parent account, and its first password.

    The username is the phone number. "taken" holds the usernames in use, in small letters.
    """
    username, letter = phone, "b"
    while username in taken:  # for example a teacher who is also a parent
        username, letter = f"{phone}{letter}", chr(ord(letter) + 1)
    taken.add(username)
    letters = "".join(secrets.choice(LETTERS) for _ in range(10))
    password = f"{letters[:5]}-{letters[5:]}"
    # A full-strength scramble takes long, and an import makes hundreds. That is safe
    # here because the password is random. Django upgrades it at the first login.
    hasher = PBKDF2PasswordHasher()
    user = User(
        username=username, first_name=first_name, last_name=last_name, phone=phone, role="parent",
        email=email,
        password=hasher.encode(password, hasher.salt(), iterations=20_000),
        must_change_password=True,
    )
    return user, password


def usernames():
    return {name.lower() for name in User.objects.values_list("username", flat=True)}
