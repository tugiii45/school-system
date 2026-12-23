from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from school.models import Guardianship, School

from .authentication import StudentAuthentication, StudentToken
from .models import StudentPin


class PinSerializer(serializers.Serializer):
    pin = serializers.RegexField(
        r"^[0-9]{4}\Z", error_messages={"invalid": "Use exactly 4 numbers."}
    )


class ParentPinView(APIView):
    """Shared by the two views below: find the parent's own child, read the PIN."""

    permission_classes = [RolePermission]
    write_roles = ("parent",)

    def read(self, request, link_id):
        link = get_object_or_404(
            Guardianship.objects.select_related("learner"), id=link_id, parent=request.user
        )
        form = PinSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        return link, form.validated_data["pin"]


class SetPinView(ParentPinView):
    def post(self, request, link_id):
        link, pin = self.read(request, link_id)
        StudentPin.choose(link.learner, pin)
        return Response({"has_pin": True})


class EnterView(ParentPinView):
    def post(self, request, link_id):
        link, pin = self.read(request, link_id)
        if link.learner.status != "active":
            raise ValidationError("This learner is no longer at the school.")
        if not link.consent_at:
            raise ValidationError("First give consent on the My Children page.")
        saved = StudentPin.objects.filter(learner=link.learner).first()
        if not saved:
            raise ValidationError("Choose a PIN for this child first.")
        if saved.is_locked:
            raise ValidationError("Too many wrong tries. Wait 15 minutes, or choose a new PIN.")
        if not saved.check_pin(pin):
            raise ValidationError("Wrong PIN.")
        return Response({"token": str(StudentToken.for_link(link))})


class StudentView(APIView):
    """Base for every page a child can open. request.user.learner is the child."""

    authentication_classes = [StudentAuthentication]
    permission_classes = [RolePermission]
    read_roles = write_roles = ("student",)


class StudentMeView(StudentView):
    def get(self, request):
        learner = request.user.learner
        return Response({
            "first_name": learner.first_name,
            "full_name": learner.full_name,
            "classroom_name": str(learner.classroom) if learner.classroom else "",
            "school_name": School.get().name,
        })
