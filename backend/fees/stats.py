"""Balances and totals. Every page and the dashboard use these."""

from collections import defaultdict
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from attendance.stats import current_period
from school.models import Learner

from .models import Charge, Payment


def money(amount):
    """1234.5 becomes KES 1,234.50, and 1000 becomes KES 1,000."""
    text = f"{abs(amount):,.2f}".removesuffix(".00")
    return f"{'-' if amount < 0 else ''}KES {text}"


def accounts_for(learners):
    """{learner id: {"charged", "paid", "balance"}}. A minus balance means they paid extra."""
    result = defaultdict(lambda: {"charged": Decimal(0), "paid": Decimal(0)})
    charges = Charge.objects.filter(learner__in=learners).order_by()
    for row in charges.values("learner").annotate(total=Sum("amount")):
        result[row["learner"]]["charged"] = row["total"]
    payments = Payment.counted().filter(learner__in=learners).order_by()
    for row in payments.values("learner").annotate(total=Sum("amount")):
        result[row["learner"]]["paid"] = row["total"]
    return {
        x.id: {**result[x.id], "balance": result[x.id]["charged"] - result[x.id]["paid"]}
        for x in learners
    }


def ledger(learner):
    """Every charge and payment in order, with the balance after each."""
    entries = [
        {"date": c.created_at, "text": f"{c.name}, {c.term}", "amount": c.amount, "payment": None,
         "receipt": "", "is_test": False}
        for c in learner.charges.select_related("term")
    ] + [
        {
            "date": p.paid_at, "amount": -p.amount, "payment": p.id,
            "receipt": p.receipt_number, "is_test": p.is_test,
            "text": " ".join(x for x in (p.get_method_display(), "payment", p.reference) if x),
        }
        for p in Payment.counted().filter(learner=learner)
    ]
    entries.sort(key=lambda e: e["date"])
    balance = Decimal(0)
    for e in entries:
        balance += e["amount"]
        e["balance"] = balance
    return entries


def parent_fees(parent):
    children = list(Learner.objects.filter(guardianships__parent=parent))
    total = sum(a["balance"] for a in accounts_for(children).values())
    note = "Nothing to pay" if total == 0 else "Paid in advance" if total < 0 else "To pay"
    return {"fee_balance": {"value": money(abs(total)), "note": note}}


def school_fees():
    learners = list(Learner.objects.all())
    accounts = accounts_for(learners).values()
    charged = sum(a["charged"] for a in accounts)
    # Extra money from one family doesn't cover another family's balance.
    covered = sum(min(a["paid"], a["charged"]) for a in accounts if a["charged"] > 0)
    share = f"{int(100 * covered / charged)}%" if charged > 0 else "–"
    return {"fees_collected": {"value": share, "note": "Of all fees billed" if charged else "Nothing billed yet"}}


def bursar_fees():
    learners = list(Learner.objects.all())
    accounts = list(accounts_for(learners).values())
    owing = [a["balance"] for a in accounts if a["balance"] > 0]
    start, label = current_period()
    payments = Payment.counted()
    collected = payments.filter(paid_at__date__gte=start).aggregate(t=Sum("amount"))["t"] or 0
    unmatched = payments.filter(learner__isnull=True).count()

    groups = [0, 0, 0, 0]
    for a in accounts:
        if a["charged"] <= 0:
            continue
        share = a["paid"] / a["charged"]
        groups[0 if share >= 1 else 1 if share >= Decimal("0.5") else 2 if share > 0 else 3] += 1
    total = sum(groups)
    names = ("Paid in full", "Over half paid", "Under half paid", "Nothing paid")
    exact = [100 * g / total for g in groups] if total else []
    shares = [int(e) for e in exact]
    for i in sorted(range(len(exact)), key=lambda i: shares[i] - exact[i])[: 100 - sum(shares)]:
        shares[i] += 1

    recent = payments.select_related("learner")[:5]
    return {
        "collected": {"value": money(collected), "note": label},
        "outstanding": {"value": money(sum(owing)), "note": "All terms"},
        "payments_today": {
            "value": str(payments.filter(paid_at__date=timezone.localdate()).count()), "note": "Today",
        },
        "unmatched": {"value": str(unmatched), "note": "Need checking" if unmatched else "All matched"},
        "in_arrears": {"value": str(len(owing)), "note": "Learners"},
        "performance": [{"label": n, "percent": s} for n, s in zip(names, shares)],
        "payments": [
            {
                "id": p.id,
                "learner": p.learner.full_name if p.learner else f"Unknown ({p.account_typed})",
                "method": p.get_method_display(),
                "matched": p.learner_id is not None,
                "amount": money(p.amount),
                "paid_at": p.paid_at,
            }
            for p in recent
        ],
    }
