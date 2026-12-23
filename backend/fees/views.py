from datetime import timedelta
from hmac import compare_digest

from django.conf import settings
from django.db.models import ProtectedError, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from results.views import send_pdf
from school.models import Learner

from . import mpesa, services
from .documents import receipt_pdf, statement_pdf
from .models import Charge, FeeItem, Payment, StkRequest
from .serializers import (
    AssignSerializer,
    BillSerializer,
    ChargeSerializer,
    FeeItemSerializer,
    PaymentSerializer,
    PaySerializer,
    ReasonSerializer,
    RecordSerializer,
)
from .stats import accounts_for, ledger


def read(serializer_class, request):
    form = serializer_class(data=request.data)
    form.is_valid(raise_exception=True)
    return form.validated_data


class MoneyView(APIView):
    """The bursar handles money. The administrator can look, but not change it."""

    permission_classes = [RolePermission]
    read_roles = ("bursar", "admin")
    write_roles = ("bursar",)


class FeeItemViewSet(viewsets.ModelViewSet):
    queryset = FeeItem.objects.all()
    serializer_class = FeeItemSerializer
    permission_classes = [RolePermission]
    read_roles = ("bursar", "admin")
    write_roles = ("bursar",)

    def perform_destroy(self, item):
        try:
            item.delete()
        except ProtectedError:
            raise ValidationError("Learners were already charged for this, so it can't be deleted.")


class BillView(MoneyView):
    def post(self, request):
        data = read(BillSerializer, request)
        if not FeeItem.objects.filter(**data).exists():
            raise ValidationError("Add the fees for this grade first.")
        return Response({"billed": services.bill_grade(data["term"], data["grade"], request.user)})


class AccountsView(MoneyView):
    """Every learner with their balance."""

    def get(self, request):
        learners = list(
            Learner.objects.select_related("classroom").prefetch_related("guardianships__parent")
        )
        accounts = accounts_for(learners)
        return Response([
            {
                "id": x.id,
                "name": x.full_name,
                "admission_number": x.admission_number,
                "classroom_name": str(x.classroom) if x.classroom else "",
                "status": x.status,
                "phones": [g.parent.phone for g in x.guardianships.all() if g.parent.phone],
                **accounts[x.id],
            }
            for x in learners
            # Learners who left are shown only while money is still open.
            if x.status == "active" or accounts[x.id]["balance"] != 0
        ])


class AccountView(MoneyView):
    """One learner's account: read it, or add an extra charge or a discount."""

    def get(self, request, pk):
        learner = get_object_or_404(Learner.objects.select_related("classroom"), pk=pk)
        return Response({"entries": ledger(learner), **accounts_for([learner])[learner.id]})

    def post(self, request, pk):
        learner = get_object_or_404(Learner, pk=pk)
        data = read(ChargeSerializer, request)
        if data["kind"] == "discount":
            data["amount"] = -data["amount"]
        Charge.objects.create(learner=learner, created_by=request.user, **data)
        return self.get(request, pk)


NEWEST = 300  # how many payments the page shows at once


class PaymentsView(MoneyView):
    def get(self, request):
        payments = Payment.objects.select_related("learner").prefetch_related("log__by")
        if request.query_params.get("unmatched"):
            payments = payments.filter(learner__isnull=True, reversed_at__isnull=True)
            return Response(PaymentSerializer(payments, many=True).data)
        # Searches every payment, not only the newest ones. Each word must be found.
        for word in request.query_params.get("search", "").split()[:6]:
            found = Q()
            for field in (
                "reference", "payer", "account_typed", "learner__admission_number",
                "learner__first_name", "learner__middle_name", "learner__last_name",
            ):
                found |= Q(**{f"{field}__icontains": word})
            receipt = word.upper().removeprefix("RCT")
            if receipt != word.upper() and receipt.isascii() and receipt.isdigit():
                found |= Q(pk=int(receipt[:15]))
            payments = payments.filter(found)
        return Response(PaymentSerializer(payments[:NEWEST], many=True).data)

    def post(self, request):
        payment = services.record_payment(request.user, **read(RecordSerializer, request))
        return Response(PaymentSerializer(payment).data, status=201)


class AssignView(MoneyView):
    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk, reversed_at__isnull=True)
        data = read(AssignSerializer, request)
        if payment.learner and not data["reason"]:
            raise ValidationError({"reason": "Say why you are moving this payment."})
        services.assign_payment(payment, data["learner"], request.user, data["reason"])
        return Response(PaymentSerializer(payment).data)


class ReverseView(MoneyView):
    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk, reversed_at__isnull=True)
        services.reverse_payment(payment, request.user, read(ReasonSerializer, request)["reason"])
        return Response(PaymentSerializer(payment).data)


def own_children(user, learners):
    """Parents are limited to their own children. The bursar and administrator are not."""
    return learners.filter(guardianships__parent=user) if user.role == "parent" else learners


class ReceiptView(APIView):
    permission_classes = [RolePermission]
    read_roles = ("bursar", "admin", "parent")

    def get(self, request, pk):
        payments = Payment.objects.select_related("learner__classroom")
        if request.user.role == "parent":
            payments = payments.filter(learner__guardianships__parent=request.user)
        payment = get_object_or_404(payments, pk=pk)
        return send_pdf(receipt_pdf(payment), payment.receipt_number)


class StatementView(APIView):
    permission_classes = [RolePermission]
    read_roles = ("bursar", "admin", "parent")

    def get(self, request, pk):
        learner = get_object_or_404(own_children(request.user, Learner.objects.all()), pk=pk)
        return send_pdf(statement_pdf(learner), "fee-statement")


# Parents


def stk_data(stk):
    return {
        "id": stk.id, "status": stk.status, "message": stk.message, "amount": stk.amount,
        "payment": stk.payment_id,
    }


class ChildrenView(APIView):
    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request):
        children = list(
            Learner.objects.filter(guardianships__parent=request.user).select_related("classroom")
        )
        accounts = accounts_for(children)
        recent = timezone.now() - timedelta(days=1)
        return Response({
            "mpesa_ready": mpesa.is_ready(),
            "test_mode": mpesa.is_test(),
            "paybill": "" if mpesa.is_test() else settings.MPESA_SHORTCODE,
            "phone": request.user.phone,
            "children": [
                {
                    "id": x.id,
                    "name": x.full_name,
                    "admission_number": x.admission_number,
                    "entries": ledger(x),
                    **accounts[x.id],
                    # Prompts we never heard back about. The page asks about them again.
                    "waiting": [
                        s.id for s in x.stk_requests.filter(
                            parent=request.user, status="pending", created_at__gte=recent)
                    ],
                }
                for x in children
            ],
        })


class PayView(APIView):
    """Sends the M-Pesa prompt to a phone."""

    permission_classes = [RolePermission]
    write_roles = ("parent",)

    def post(self, request):
        data = read(PaySerializer, request)
        learner = get_object_or_404(
            Learner, pk=data["learner"], guardianships__parent=request.user
        )
        if not mpesa.is_ready():
            raise ValidationError("M-Pesa payments are not set up yet.")
        just_now = timezone.now() - timedelta(seconds=60)
        if StkRequest.objects.filter(
            parent=request.user, status="pending", created_at__gte=just_now
        ).exists():
            raise ValidationError("A request was just sent. Finish it on your phone, or wait a minute.")
        try:
            phone = mpesa.clean_phone(data["phone"])
            checkout_id = mpesa.send_prompt(phone, data["amount"], learner.admission_number)
        except mpesa.MpesaError as err:
            raise ValidationError(str(err))
        stk = StkRequest.objects.create(
            learner=learner, parent=request.user, phone=phone, amount=data["amount"],
            checkout_id=checkout_id,
        )
        return Response(stk_data(stk), status=201)


class PayStatusView(APIView):
    """The page asks this every few seconds until the parent has paid or cancelled."""

    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request, pk):
        stk = get_object_or_404(StkRequest, pk=pk, parent=request.user)
        if stk.status == "pending":
            try:
                services.check_prompt(stk)
            except mpesa.MpesaError:
                pass  # no answer this time, the page will ask again
        return Response(stk_data(stk))


# Safaricom


class CallbackView(APIView):
    """Messages from Safaricom. They can't log in, so the address holds a secret."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, secret, kind):
        wanted = settings.MPESA_CALLBACK_SECRET
        if not wanted or not compare_digest(secret.encode(), wanted.encode()):
            raise Http404
        data = request.data if isinstance(request.data, dict) else {}
        if kind == "stk":
            try:
                answer = data["Body"]["stkCallback"]
                details = (answer.get("CallbackMetadata") or {}).get("Item", [])
                receipt = next((i.get("Value") for i in details if i.get("Name") == "MpesaReceiptNumber"), "")
                services.prompt_answered(str(answer["CheckoutRequestID"]), str(receipt or ""))
            except (KeyError, TypeError, AttributeError, mpesa.MpesaError):
                pass  # the parent's page or check_mpesa will ask again
        elif kind == "confirm":
            services.paybill_received(data)
        # "validate" accepts every payment. Unknown accounts go to the bursar's list.
        return Response({"ResultCode": 0, "ResultDesc": "Accepted"})
