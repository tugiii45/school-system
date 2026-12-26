from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from school.enrol import clean_phone
from school.models import Learner
from school.serializers import person_name

from . import messages, services
from .models import SmsMessage, SmsSettings
from .provider import SmsProblem

NEWEST = 200  # how many messages the page shows at once


class SmsSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SmsSettings
        fields = ("absence", "payment", "reminder", "reset")


class SmsMessageSerializer(serializers.ModelSerializer):
    kind_name = serializers.CharField(source="get_kind_display")
    status_name = serializers.CharField(source="get_status_display")
    person_name = serializers.SerializerMethodField()
    learner_name = serializers.SerializerMethodField()

    class Meta:
        model = SmsMessage
        fields = (
            "id", "kind_name", "status", "status_name", "person_name", "learner_name", "phone",
            "sent_to", "text", "problem", "parts", "can_retry", "created_at",
        )

    def get_person_name(self, message):
        return person_name(message.person) if message.person else ""

    def get_learner_name(self, message):
        return message.learner.full_name if message.learner else ""


class SettingsView(APIView):
    """Which messages the school sends, and how sending is set up."""

    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def get(self, request):
        month = timezone.localdate().replace(day=1)
        sent = SmsMessage.objects.filter(status="sent", created_at__date__gte=month)
        mode = services.mode()
        return Response({
            **SmsSettingsSerializer(SmsSettings.get()).data,
            "mode": mode,
            "test_number": clean_phone(settings.SMS_TEST_NUMBER) if mode in ("test", "sandbox") else "",
            "test_limit": settings.SMS_TEST_LIMIT,
            "sent_this_month": sum(m.parts for m in sent.only("text")),
        })

    def patch(self, request):
        form = SmsSettingsSerializer(SmsSettings.get(), data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        form.save()
        return self.get(request)


class MessagesView(APIView):
    permission_classes = [RolePermission]
    read_roles = ("admin",)

    def get(self, request):
        services.tidy()
        found = SmsMessage.objects.select_related("person", "learner")
        if request.query_params.get("status") == "failed":
            found = found.filter(status="failed")
        for word in request.query_params.get("search", "").split()[:6]:
            q = Q()
            for field in ("phone", "text", "person__first_name", "person__last_name",
                          "learner__first_name", "learner__last_name", "learner__admission_number"):
                q |= Q(**{f"{field}__icontains": word})
            found = found.filter(q)
        return Response(SmsMessageSerializer(found[:NEWEST], many=True).data)


class RetryView(APIView):
    permission_classes = [RolePermission]
    write_roles = ("admin",)

    def post(self, request, pk):
        message = get_object_or_404(SmsMessage.objects.select_related("person"), pk=pk)
        if not message.can_retry:
            raise ValidationError("This message can't be sent again.")
        try:
            services.retry(message)
        except SmsProblem as problem:
            raise ValidationError(str(problem))
        message.refresh_from_db()
        return Response(SmsMessageSerializer(message).data)


class RemindersSerializer(serializers.Serializer):
    learners = serializers.ListField(
        child=serializers.IntegerField(), allow_empty=False, max_length=5000)
    preview = serializers.BooleanField(default=False)


class RemindersView(APIView):
    """The bursar sends fee reminders. With "preview", it only counts and shows an example."""

    permission_classes = [RolePermission]
    write_roles = ("bursar",)

    def post(self, request):
        form = RemindersSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        if not SmsSettings.get().reminder:
            raise ValidationError("The administrator has switched off fee reminders.")
        learners = list(Learner.objects.filter(pk__in=form.validated_data["learners"]))
        if not form.validated_data["preview"]:
            return Response({"sent": messages.send_reminders(learners)})
        plan = messages.reminder_plan(learners)
        first = plan["send"][0] if plan["send"] else None
        return Response({
            "mode": services.mode(),
            "learners": len(plan["send"]),
            "messages": sum(len(parents) for _, _, parents in plan["send"]),
            "reminded": plan["reminded"],
            "no_phone": plan["no_phone"],
            "example": services.plain(messages.reminder_text(first[0], first[1])) if first else "",
        })
