"""The student login.

A parent logs in, picks a child and the child types a PIN. The browser then swaps
the parent's token for a student token. Because it is a different type of token,
every normal page (fees, attendance, other children) refuses it automatically.
"""

from datetime import timedelta

from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import Token

from school.models import Guardianship


class StudentToken(Token):
    token_type = "student"
    lifetime = timedelta(hours=8)

    @classmethod
    def for_link(cls, link):
        token = cls()
        token["link"] = link.id
        return token


class StudentUser:
    """What request.user is while a child is using the student view."""

    is_authenticated = True
    is_active = True
    role = "student"

    def __init__(self, link):
        learner = link.learner
        self.link = link  # through which parent the child came in
        self.learner = learner
        self.pk = f"student-{learner.pk}"


class StudentAuthentication(JWTAuthentication):
    def get_validated_token(self, raw_token):
        try:
            return StudentToken(raw_token)
        except TokenError:
            raise AuthenticationFailed("Ask your parent to open the student view again.")

    def get_user(self, token):
        # Checked on every request, so access ends at once if the school removes the
        # link, the learner leaves, or the parent withdraws consent.
        link = (
            Guardianship.objects.select_related("learner__classroom")
            .filter(
                id=token.get("link"),
                parent__is_active=True,
                learner__status="active",
                consent_at__isnull=False,
            )
            .first()
        )
        if not link:
            raise AuthenticationFailed("The student view is closed for this learner.")
        return StudentUser(link)
