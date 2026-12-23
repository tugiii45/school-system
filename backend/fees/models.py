from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from school.models import Classroom, Learner, Term

ONE = MinValueValidator(1)


class FeeItem(models.Model):
    """One line of the fee structure, for example Lunch, Grade 4, Term 1: 3,000."""

    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name="fee_items")
    grade = models.SmallIntegerField(choices=Classroom.Grade.choices)
    name = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[ONE])

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["term", "grade", "name"], name="one_fee_item")
        ]

    def __str__(self):
        return f"{self.name}, {self.get_grade_display()}, {self.term}: {self.amount}"


class Charge(models.Model):
    """Money a learner owes. Discounts and bursaries are saved as minus amounts.

    Charges are never edited or deleted. A mistake is put right with another charge,
    so the account always shows what happened.
    """

    class Kind(models.TextChoices):
        FEE = "fee", "Fee"
        EXTRA = "extra", "Extra charge"
        DISCOUNT = "discount", "Discount or bursary"

    learner = models.ForeignKey(Learner, on_delete=models.PROTECT, related_name="charges")
    term = models.ForeignKey(Term, on_delete=models.PROTECT, related_name="charges")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    name = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    item = models.ForeignKey(
        FeeItem, on_delete=models.PROTECT, null=True, blank=True, related_name="charges"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            # Billing the same class twice can't charge anyone twice.
            models.UniqueConstraint(fields=["learner", "item"], name="bill_item_once")
        ]

    def __str__(self):
        return f"{self.learner}: {self.name} {self.amount}"


class Payment(models.Model):
    """Money received. It can be reversed with a reason, but never deleted."""

    class Method(models.TextChoices):
        MPESA = "mpesa", "M-Pesa"
        BANK = "bank", "Bank"
        CASH = "cash", "Cash"

    # Empty when an M-Pesa payment came with an unknown admission number.
    learner = models.ForeignKey(
        Learner, on_delete=models.PROTECT, null=True, blank=True, related_name="payments"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[ONE])
    method = models.CharField(max_length=5, choices=Method.choices)
    # The M-Pesa code or bank slip number.
    reference = models.CharField(max_length=40, blank=True)
    paid_at = models.DateTimeField()
    payer = models.CharField(max_length=100, blank=True)
    account_typed = models.CharField(max_length=60, blank=True)
    # Made with Safaricom's sandbox. Left out of every total once the site goes live.
    is_test = models.BooleanField(default=False)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    reversed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-paid_at", "-id"]
        constraints = [
            # The heart of "never count a payment twice".
            models.UniqueConstraint(
                fields=["method", "reference"],
                condition=~models.Q(reference=""),
                name="one_payment_per_reference",
            )
        ]

    def __str__(self):
        return f"{self.receipt_number}: {self.amount}"

    @property
    def receipt_number(self):
        return f"RCT{self.pk:06}"

    @classmethod
    def counted(cls):
        """The payments that count towards balances and totals."""
        payments = cls.objects.filter(reversed_at__isnull=True)
        return payments.exclude(is_test=True) if settings.MPESA_ENV == "production" else payments


class PaymentLog(models.Model):
    """Who did what to a payment, and why."""

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="log")
    text = models.CharField(max_length=300)
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["at", "id"]

    def __str__(self):
        return self.text


class StkRequest(models.Model):
    """A payment prompt sent to a parent's phone."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting"
        PAID = "paid", "Paid"
        FAILED = "failed", "Not paid"

    learner = models.ForeignKey(Learner, on_delete=models.PROTECT, related_name="stk_requests")
    parent = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    phone = models.CharField(max_length=12)
    amount = models.PositiveIntegerField(validators=[ONE])
    checkout_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=7, choices=Status.choices, default=Status.PENDING)
    message = models.CharField(max_length=200, blank=True)
    receipt = models.CharField(max_length=40, blank=True)
    payment = models.OneToOneField(
        Payment, on_delete=models.PROTECT, null=True, blank=True, related_name="stk"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.learner}: {self.amount}, {self.get_status_display()}"
