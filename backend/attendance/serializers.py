from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from school.models import Classroom

from .models import AttendanceRecord

CORRECTION_DAYS = 7  # how far back a teacher may fix the register


class DateSerializer(serializers.Serializer):
    date = serializers.DateField(default=timezone.localdate)

    def validate_date(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("You can't open a register for a future day.")
        return date


class RegisterQuerySerializer(DateSerializer):
    classroom = serializers.PrimaryKeyRelatedField(queryset=Classroom.objects.all())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # A teacher can only choose from their own classes.
        user = self.context["request"].user
        if user.role != "admin":
            self.fields["classroom"].queryset = Classroom.objects.filter(class_teacher=user)


class MarkSerializer(serializers.Serializer):
    learner = serializers.IntegerField()
    status = serializers.ChoiceField(choices=AttendanceRecord.Status.choices)
    note = serializers.CharField(max_length=200, allow_blank=True, default="")


class RegisterSaveSerializer(RegisterQuerySerializer):
    marks = MarkSerializer(many=True, allow_empty=False)
    # The "saved_at" of the register this person was looking at. Empty means they saw an
    # unmarked one. It shows whether someone else has saved the register since then.
    base = serializers.DateTimeField(required=False, allow_null=True)

    def validate(self, data):
        if not may_edit(self.context["request"].user, data["date"]):
            raise serializers.ValidationError(
                f"Teachers can change the register for {CORRECTION_DAYS} days. "
                "Ask the administrator to correct older days."
            )
        in_class = set(
            data["classroom"].learners.filter(status="active").values_list("id", flat=True)
        )
        marked = [mark["learner"] for mark in data["marks"]]
        if len(marked) != len(set(marked)) or set(marked) != in_class:
            raise serializers.ValidationError(
                "The class list has changed. Reload the page and mark every learner."
            )
        return data


def may_edit(user, date):
    return user.role == "admin" or date >= timezone.localdate() - timedelta(days=CORRECTION_DAYS)
