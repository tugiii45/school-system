from rest_framework import viewsets
from rest_framework.generics import RetrieveAPIView

from .models import User
from .permissions import RolePermission
from .serializers import MeSerializer, UserSerializer


class MeView(RetrieveAPIView):
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user


class UserViewSet(viewsets.ModelViewSet):
    """Staff and parent accounts. Accounts are switched off, never deleted."""

    queryset = User.objects.order_by("first_name", "last_name", "username")
    serializer_class = UserSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)
    http_method_names = ["get", "post", "patch", "head", "options"]
