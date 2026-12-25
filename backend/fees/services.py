"""Everything that changes money. Each function saves all of its work, or none of it."""

from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from school.models import Learner
from sms.messages import payment_received

from . import mpesa
from .models import Charge, FeeItem, Payment, PaymentLog, StkRequest


def tell_parents(payment):
    """After saving, and "robust": a problem with SMS never loses a payment."""
    transaction.on_commit(lambda: payment_received(payment.pk), robust=True)


@transaction.atomic
def bill_grade(term, grade, user):
    """Charges every active learner in a grade. Safe to run again: nobody pays twice."""
    items = FeeItem.objects.filter(term=term, grade=grade)
    learners = Learner.objects.filter(classroom__grade=grade, status="active")
    done = set(Charge.objects.filter(item__in=items).values_list("learner", "item"))
    new = [
        Charge(learner=x, term=term, kind="fee", name=i.name, amount=i.amount, item=i, created_by=user)
        for x in learners for i in items if (x.id, i.id) not in done
    ]
    Charge.objects.bulk_create(new)
    return len({c.learner_id for c in new})


@transaction.atomic
def record_payment(user, **fields):
    """Cash, bank, or an M-Pesa payment the bursar types in."""
    payment = Payment.objects.create(recorded_by=user, **fields)
    PaymentLog.objects.create(payment=payment, by=user, text="Recorded by hand")
    tell_parents(payment)
    return payment


@transaction.atomic
def assign_payment(payment, learner, user, reason=""):
    """Gives an unmatched payment to a learner, or moves one that went to the wrong child."""
    before = payment.learner
    payment.learner = learner
    payment.save(update_fields=["learner"])
    text = f"Moved from {before} to {learner}: {reason}" if before else f"Matched to {learner}"
    PaymentLog.objects.create(payment=payment, by=user, text=text[:300])
    tell_parents(payment)


@transaction.atomic
def reverse_payment(payment, user, reason):
    payment.reversed_at = timezone.now()
    payment.save(update_fields=["reversed_at"])
    PaymentLog.objects.create(payment=payment, by=user, text=f"Reversed: {reason}"[:300])


# M-Pesa. Safaricom can report one payment in up to three ways: our question about the
# prompt, its answer to the prompt, and its message about the Paybill. They come in any
# order, more than once, and only the last two carry the M-Pesa code. The functions
# below make sure all of them end up as one payment.


def check_prompt(stk):
    """Asks Safaricom whether the parent paid, and saves the payment if so."""
    if stk.status == "paid":
        return stk
    status, message = mpesa.ask_status(stk.checkout_id)
    if status == "paid":
        complete_prompt(stk)
    elif status == "failed":
        # Not if another message has marked it paid in the meantime.
        StkRequest.objects.filter(pk=stk.pk, status="pending").update(
            status="failed", message=message
        )
    stk.refresh_from_db()
    return stk


@transaction.atomic
def complete_prompt(stk):
    # Only one caller can win this update, so only one can save the payment.
    won = StkRequest.objects.filter(pk=stk.pk).exclude(status="paid").update(
        status="paid", message=""
    )
    stk.refresh_from_db()
    if won:
        stk.payment = find_paybill_copy(stk)
        if not stk.payment:
            stk.payment = Payment.objects.create(
                learner=stk.learner, amount=stk.amount, method="mpesa", reference=stk.receipt,
                paid_at=timezone.now(), payer=stk.phone, account_typed=stk.learner.admission_number,
                is_test=mpesa.is_test(),
            )
            tell_parents(stk.payment)
        stk.save(update_fields=["payment"])
        PaymentLog.objects.create(payment=stk.payment, text="Paid from the parent's page")
    elif stk.receipt and stk.payment and not stk.payment.reference:
        add_code(stk.payment, stk.receipt)


def find_paybill_copy(stk):
    """The same payment, if the Paybill message arrived first."""
    copies = Payment.objects.filter(method="mpesa", stk__isnull=True)
    if stk.receipt:
        return copies.filter(reference=stk.receipt).first()
    return copies.filter(
        learner=stk.learner, amount=stk.amount, created_at__gte=stk.created_at,
        recorded_by__isnull=True,
    ).order_by("created_at").first()


def add_code(payment, code):
    """Fills in the M-Pesa code when it arrives after the payment was saved."""
    if not Payment.objects.filter(method="mpesa", reference=code).exists():
        payment.reference = code
        payment.save(update_fields=["reference"])


def prompt_answered(checkout_id, receipt):
    """Safaricom's answer to a prompt. Anyone could fake one, so we don't believe it.
    We only note the code, then ask Safaricom ourselves."""
    stk = StkRequest.objects.filter(checkout_id=checkout_id).first()
    if not stk:
        return
    if receipt and not stk.receipt:
        stk.receipt = receipt[:40]
        stk.save(update_fields=["receipt"])
    if stk.status == "paid":
        complete_prompt(stk)  # only adds the code
    else:
        check_prompt(stk)


@transaction.atomic
def paybill_received(data):
    """A payment made from the M-Pesa menu to the school's Paybill. Returns the payment."""
    code = str(data.get("TransID", "")).strip().upper()[:40]
    try:
        amount = Decimal(str(data.get("TransAmount")))
    except InvalidOperation:
        return None
    if not code or not amount.is_finite() or amount < 1:
        return None
    existing = Payment.objects.filter(method="mpesa", reference=code).first()
    if existing:
        return existing

    account = str(data.get("BillRefNumber", "")).strip()[:60]
    learner = Learner.objects.filter(admission_number__iexact=account.replace(" ", "")).first()

    # A prompt also reaches the Paybill, so this may be one we already counted.
    prompt = StkRequest.objects.filter(
        learner=learner, amount=amount, status="paid", payment__reference="",
        created_at__gte=timezone.now() - timedelta(days=1),
    ).order_by("created_at").first() if learner else None
    if prompt:
        add_code(prompt.payment, code)
        return prompt.payment

    try:
        paid_at = timezone.make_aware(datetime.strptime(str(data.get("TransTime")), "%Y%m%d%H%M%S"))
    except ValueError:
        paid_at = timezone.now()
    names = (data.get(n) for n in ("FirstName", "MiddleName", "LastName"))
    payment, created = Payment.objects.get_or_create(
        method="mpesa", reference=code,
        defaults={
            "learner": learner, "amount": amount, "paid_at": paid_at, "account_typed": account,
            "payer": " ".join(str(n) for n in names if n)[:100], "is_test": mpesa.is_test(),
        },
    )
    if created:
        PaymentLog.objects.create(
            payment=payment, text="Received on the Paybill" + ("" if learner else ", no learner found")
        )
        tell_parents(payment)
    return payment
