from datetime import datetime, time

from django.utils import timezone
from rest_framework import serializers

from school.models import Classroom, Learner, Term

from .models import FeeItem, Payment
from .stats import money


class FeeItemSerializer(serializers.ModelSerializer):
    is_billed = serializers.SerializerMethodField()

    class Meta:
        model = FeeItem
        fields = ("id", "term", "grade", "name", "amount", "is_billed")

    def get_is_billed(self, item):
        return item.charges.exists()

    def validate(self, data):
        if self.instance and self.instance.charges.exists():
            raise serializers.ValidationError(
                "Learners were already charged for this. Add an extra charge or a discount instead."
            )
        return data


class BillSerializer(serializers.Serializer):
    term = serializers.PrimaryKeyRelatedField(queryset=Term.objects.all())
    grade = serializers.ChoiceField(choices=Classroom.Grade.choices)


class ChargeSerializer(serializers.Serializer):
    """An extra charge or a discount for one learner."""

    term = serializers.PrimaryKeyRelatedField(queryset=Term.objects.all())
    kind = serializers.ChoiceField(choices=("extra", "discount"))
    name = serializers.CharField(max_length=100)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1)


class PaymentSerializer(serializers.ModelSerializer):
    learner_name = serializers.SerializerMethodField()
    receipt_number = serializers.CharField(read_only=True)
    method_name = serializers.CharField(source="get_method_display", read_only=True)
    log = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = (
            "id", "receipt_number", "learner", "learner_name", "amount", "method", "method_name",
            "reference", "paid_at", "payer", "account_typed", "is_test", "reversed_at", "log",
        )

    def get_learner_name(self, p):
        return str(p.learner) if p.learner else ""

    def get_log(self, p):
        return [
            {"text": x.text, "at": x.at, "by": (x.by.get_full_name() or x.by.username) if x.by else ""}
            for x in p.log.all()
        ]


class RecordSerializer(serializers.Serializer):
    learner = serializers.PrimaryKeyRelatedField(queryset=Learner.objects.all())
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1)
    method = serializers.ChoiceField(choices=Payment.Method.choices)
    reference = serializers.CharField(max_length=40, allow_blank=True, default="")
    paid_on = serializers.DateField()

    def validate_paid_on(self, date):
        if date > timezone.localdate():
            raise serializers.ValidationError("This can't be in the future.")
        return date

    def validate(self, data):
        reference = data["reference"].strip().upper()
        if not reference and data["method"] != "cash":
            raise serializers.ValidationError({"reference": "Enter the M-Pesa code or bank slip number."})
        old = Payment.objects.filter(method=data["method"], reference=reference).first()
        if reference and old:
            raise serializers.ValidationError(
                f"This reference is already saved as {old.receipt_number} for {money(old.amount)}."
            )
        day = data.pop("paid_on")
        now = timezone.localtime()
        when = now.time() if day == now.date() else time(12)
        return {**data, "reference": reference, "paid_at": timezone.make_aware(datetime.combine(day, when.replace(tzinfo=None)))}


class AssignSerializer(serializers.Serializer):
    learner = serializers.PrimaryKeyRelatedField(queryset=Learner.objects.all())
    reason = serializers.CharField(max_length=150, allow_blank=True, default="")


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200)


class PaySerializer(serializers.Serializer):
    learner = serializers.IntegerField()
    phone = serializers.CharField(max_length=20)
    # M-Pesa takes whole shillings, up to 250,000 at a time.
    amount = serializers.IntegerField(min_value=1, max_value=250000)
