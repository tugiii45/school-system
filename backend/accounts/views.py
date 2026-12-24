import pyotp
from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import Throttled, ValidationError
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from school.models import School

from .login import LoginRefused, check_login, code_key, count_try, forget_tries
from .models import TwoStep, User
from .permissions import RolePermission
from .qr import qr_path
from .serializers import (
    LoginSerializer,
    MeSerializer,
    PasswordSerializer,
    SecuritySerializer,
    UserSerializer,
)


def tokens_for(user):
    token = RefreshToken.for_user(user)
    return {"access": str(token.access_token), "refresh": str(token)}


class LoginView(APIView):
    """Swaps a username, a password and sometimes a code for a login."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        form = LoginSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        try:
            user = check_login(**form.validated_data)
        except LoginRefused as no:
            return Response(
                {"detail": str(no), "needs_code": no.needs_code}, status=429 if no.paused else 401
            )
        return Response(tokens_for(user))


class MeView(RetrieveAPIView):
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user


class PasswordThrottle(UserRateThrottle):
    scope = "password"
    rate = "10/hour"


class PasswordView(APIView):
    """Anyone changes their own password. All their other devices are logged out."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [PasswordThrottle]

    def throttled(self, request, wait):
        raise Throttled(detail="Too many tries. Wait an hour, then try again.")

    def post(self, request):
        form = PasswordSerializer(data=request.data, context={"request": request})
        form.is_valid(raise_exception=True)
        user = request.user
        user.set_password(form.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        # The old tokens stop working now (see SIMPLE_JWT), so this device gets new ones.
        return Response(tokens_for(user))


class TwoStepView(APIView):
    """2-step verification for the person who is logged in.

    GET                    is it on?
    POST start             checks the password, then gives the QR code
    POST confirm           checks the first code, then switches it on
    POST off, POST codes   switch it off, or make new recovery codes
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        step = TwoStep.objects.filter(user=request.user, confirmed_at__isnull=False).first()
        return Response({
            "is_on": step is not None, "codes_left": step.recovery_codes.count() if step else 0,
        })

    def post(self, request, what):
        form = SecuritySerializer(data=request.data)
        form.is_valid(raise_exception=True)
        password, code = (form.validated_data.get(name, "") for name in ("password", "code"))
        step = TwoStep.objects.filter(user=request.user).first()
        is_on = step is not None and step.is_on
        if (what in ("start", "confirm")) == is_on or (what == "confirm" and not step):
            raise ValidationError("Close this and start again.")

        key = code_key(request.user)
        try:
            count_try(key, limit=5, minutes=60)
        except LoginRefused as no:
            raise Throttled(detail=str(no))
        # An open phone on a table is not enough to change this.
        if what != "confirm" and not request.user.check_password(password):
            raise ValidationError({"password": "This is not your password."})
        if what != "start" and not step.accepts(code):
            raise ValidationError({"code": "That code is not right. Wait for a new one, then try again."})
        forget_tries(key)
        return Response(getattr(self, what)(request.user, step))

    def start(self, user, step):
        secret = pyotp.random_base32()
        TwoStep.objects.update_or_create(user=user, defaults={"secret": secret, "last_slot": 0})
        # The email is only the name that the authenticator app shows.
        address = pyotp.TOTP(secret).provisioning_uri(
            name=user.email or user.username, issuer_name=School.get().name.replace(":", " ")
        )
        return {"qr": qr_path(address), "address": address, "secret": secret}

    @transaction.atomic
    def confirm(self, user, step):
        TwoStep.objects.filter(pk=step.pk).update(confirmed_at=timezone.now())
        return {"codes": step.new_recovery_codes()}

    def off(self, user, step):
        step.delete()
        return {}

    def codes(self, user, step):
        return {"codes": step.new_recovery_codes()}


class UserViewSet(viewsets.ModelViewSet):
    """Staff and parent accounts. Accounts are switched off, never deleted."""

    queryset = User.objects.select_related("two_step").order_by("first_name", "last_name", "username")
    serializer_class = UserSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)
    http_method_names = ["get", "post", "patch", "head", "options"]

    @action(detail=True, methods=["post"], url_path="two-step-off")
    def two_step_off(self, request, pk=None):
        """For someone who lost both their phone and their recovery codes."""
        user = self.get_object()
        if user == request.user:
            raise ValidationError("Use 2-step verification in the menu for your own account.")
        if user.is_superuser and not request.user.is_superuser:
            raise ValidationError("Only a superuser can change this account.")
        TwoStep.objects.filter(user=user).delete()
        forget_tries(code_key(user))
        user = self.get_queryset().get(pk=user.pk)
        return Response(self.get_serializer(user).data)
