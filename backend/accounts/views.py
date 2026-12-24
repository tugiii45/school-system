from rest_framework import viewsets
from rest_framework.exceptions import Throttled
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .permissions import RolePermission
from .serializers import MeSerializer, PasswordSerializer, UserSerializer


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
        token = RefreshToken.for_user(user)
        return Response({"access": str(token.access_token), "refresh": str(token)})


class UserViewSet(viewsets.ModelViewSet):
    """Staff and parent accounts. Accounts are switched off, never deleted."""

    queryset = User.objects.order_by("first_name", "last_name", "username")
    serializer_class = UserSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)
    http_method_names = ["get", "post", "patch", "head", "options"]
