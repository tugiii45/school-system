"""Receipts and fee statements as PDFs."""

from decimal import Decimal

from django.conf import settings
from django.utils import timezone
from reportlab.lib.pagesizes import A4, A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Spacer, Table, TableStyle

from school.models import School, Term
from school.pdf import (
    BLUE,
    GREEN,
    NAVY,
    PALE,
    RED,
    PageMarks,
    bold,
    build,
    day,
    facts,
    grid,
    heading,
    letterhead,
    right,
    right_bold,
    signatures,
    small,
    text,
    tiles,
    white,
    white_right,
)

from .stats import ledger, money
from .words import amount_in_words

MARGIN = 12 * mm


def balance_words(balance):
    """(label, amount, color) for what is left to pay."""
    if balance > 0:
        return "Balance to pay", money(balance), RED
    if balance < 0:
        return "Paid in advance", money(-balance), GREEN
    return "Balance to pay", "Nil", GREEN


def how_to_pay(school, learner):
    """The lines the administrator wrote in School Settings, and the Paybill once it is live."""
    lines = [x.strip() for x in school.payment_details.splitlines() if x.strip()]
    if settings.MPESA_ENV == "production" and settings.MPESA_SHORTCODE:
        lines.insert(0, f"M-Pesa Paybill: {settings.MPESA_SHORTCODE}")
    if lines:
        lines.append(f"Account or reference: {learner.admission_number}")
    return lines


def person(user):
    return (user.get_full_name() or user.username) if user else ""


def receipt_pdf(payment):
    school, learner = School.get(), payment.learner
    width = A5[0] - 2 * MARGIN
    stamp = "REVERSED" if payment.reversed_at else "TEST" if payment.is_test else ""

    story = [
        PageMarks("The school can confirm this receipt by its number.", stamp),
        *letterhead(school, "OFFICIAL RECEIPT", f"No. {payment.receipt_number}", width),
        Spacer(1, 5),
    ]
    if payment.reversed_at:
        story.append(text("This receipt was reversed and is no longer valid.", warning))
    elif payment.is_test:
        story.append(text("Test payment. No real money was received.", warning))

    when = timezone.localtime(payment.paid_at)
    story.append(facts([
        ("Learner", learner.full_name if learner else "Not matched yet"),
        ("Adm. no.", learner.admission_number if learner else ""),
        ("Class", (learner.classroom or "No class") if learner else ""),
        ("Date paid", f"{when:%d %b %Y, %H:%M}" if payment.method == "mpesa" else day(when)),
    ], width))

    amount = Table(
        [[text("AMOUNT RECEIVED", small), text(money(payment.amount), big_amount)],
         [text(amount_in_words(payment.amount), bold), ""]],
        colWidths=[width * 0.4, width * 0.6],
    )
    amount.setStyle(TableStyle([
        ("SPAN", (0, 1), (-1, 1)), ("BOX", (0, 0), (-1, -1), 1.2, BLUE),
        ("BACKGROUND", (0, 0), (-1, -1), PALE), ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, 0), 8), ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 9),
    ]))
    story += [Spacer(1, 7), amount, Spacer(1, 7)]

    by_hand = person(payment.recorded_by)
    details = [("Paid by", payment.payer or "–"), ("Method", payment.get_method_display())]
    if payment.reference:
        label = "M-Pesa code" if payment.method == "mpesa" else "Slip number"
        details.append((label, payment.reference))
    details.append(("Received by", by_hand or "M-Pesa, automatically"))
    story.append(facts(details, width))

    if learner and not payment.reversed_at:
        entry = next((e for e in ledger(learner) if e["payment"] == payment.id), None)
        if entry:  # test payments leave the account once the school goes live
            after = entry["balance"]
            before = after + payment.amount
            label, value, color = balance_words(after)
            old_label, old_value, _ = balance_words(before)
            old_label, label = (x.replace("Balance to pay", "Balance") for x in (old_label, label))
            story += [
                text("Fee account", heading),
                tiles([
                    (f"{old_label} before", old_value),
                    ("This payment", money(payment.amount)),
                    (f"{label} after", value, color),
                ], width),
            ]
    story += [
        Spacer(1, 48), signatures(["Received by (signature)", "School stamp"], width),
    ]
    if not payment.reversed_at:
        story += [Spacer(1, 8), text("Thank you. Please keep this receipt safe.", small)]
    return build(lambda: list(story), A5, f"Receipt {payment.receipt_number}", school, MARGIN)


def statement_pdf(learner):
    school, entries = School.get(), ledger(learner)
    margin = 14 * mm
    width = A4[0] - 2 * margin
    charges = list(learner.charges.select_related("term"))
    billed = sum((c.amount for c in charges if c.kind != "discount"), Decimal(0))
    discounts = -sum((c.amount for c in charges if c.kind == "discount"), Decimal(0))
    paid = -sum((e["amount"] for e in entries if e["payment"]), Decimal(0))
    balance = billed - discounts - paid
    label, value, color = balance_words(balance)
    parents = [link.parent for link in learner.guardianships.select_related("parent")]

    story = [
        PageMarks(f"Fee statement for {learner.full_name}, {learner.admission_number}"),
        *letterhead(school, "FEE STATEMENT", f"As at {day(timezone.now())}", width),
        Spacer(1, 6),
        facts([
            ("Learner", learner.full_name), ("Adm. no.", learner.admission_number),
            ("Class", learner.classroom or "No class"),
            ("Parent" if len(parents) < 2 else "Parents", " and ".join(person(p) for p in parents)),
        ], width),
        Spacer(1, 8),
        tiles([
            ("Total billed", money(billed)), ("Discounts and bursaries", money(discounts)),
            ("Total paid", money(paid), GREEN), (label, value, color),
        ], width),
    ]
    if any(e["is_test"] for e in entries):
        story += [Spacer(1, 6), text(
            "This statement includes test payments. No real money was received for them.", warning)]

    story += [*fees_by_term(charges, width), text("All charges and payments", heading)]
    rows = [[
        text("Date", white), text("Details", white), text("Receipt", white),
        text("Charged", white_right), text("Paid", white_right), text("Balance", white_right),
    ]]
    for e in entries:
        charged = "" if e["payment"] else plain(e["amount"])
        rows.append([
            text(day(e["date"])), text(e["text"]), text(e["receipt"]),
            text(charged, right), text(plain(-e["amount"]) if e["payment"] else "", right),
            text(plain(e["balance"]), right_bold),
        ])
    if entries:
        rows.append([
            text("Total", bold), "", "", text(plain(billed - discounts), right_bold),
            text(plain(paid), right_bold), text(plain(balance), right_bold),
        ])
        story.append(grid(rows, [width * x for x in (0.13, 0.36, 0.13, 0.125, 0.125, 0.13)], True))
        story.append(Spacer(1, 4))
        story.append(text(
            "All amounts are in Kenya Shillings (KES). A minus sign means a discount, or money paid in advance.",
            small))
    else:
        story.append(text("Nothing has been charged or paid yet."))

    end = []
    lines = how_to_pay(school, learner)
    if lines and balance > 0:
        end += [text("How to pay", heading), *[text(x) for x in lines]]
    end += [
        Spacer(1, 46), signatures(["Bursar (signature)", "Date", "School stamp"], width), Spacer(1, 6),
        text("If something looks wrong, please bring your receipts to the school office.", small),
    ]
    story.append(KeepTogether(end))
    return build(lambda: list(story), A4, "Fee statement", school, margin, pages=True)


def plain(amount):
    """Like money(), without KES in every cell."""
    return money(amount).replace("KES ", "")


def fees_by_term(charges, width):
    """What makes up the bill of the newest term, then one line for each earlier term."""
    if not charges:
        return []
    terms = sorted({c.term for c in charges}, key=lambda t: t.start_date, reverse=True)
    newest = next((t for t in terms if t == Term.current()), terms[0])
    rows = [[text(f"{newest}", white), text("Amount", white_right)]]
    for c in charges:
        if c.term == newest:
            rows.append([text(c.name), text(plain(c.amount), right)])
    total = sum(c.amount for c in charges if c.term == newest)
    rows.append([text(f"Total for {newest}", bold), text(plain(total), right_bold)])
    look = grid(rows, [width * 0.7, width * 0.3], last_is_total=True)
    story = [text("What the fees are for", heading), look]
    others = [t for t in terms if t != newest]
    if others:
        words = "   ".join(
            f"{t}: {money(sum(c.amount for c in charges if c.term == t))}" for t in others)
        story += [Spacer(1, 4), text(f"Other terms.   {words}", small)]
    return story


warning = ParagraphStyle("warning", parent=bold, textColor=RED, spaceAfter=4)
big_amount = ParagraphStyle("big_amount", parent=right_bold, fontSize=20, leading=24, textColor=NAVY)
