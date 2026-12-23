"""Receipts and fee statements as PDFs."""

from io import BytesIO

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A5
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from results.report import BLUE, LINE, PALE, body, bold, draft, heading, middle, small, text, title, white
from school.models import School

from .stats import accounts_for, ledger, money


def day(when):
    return timezone.localtime(when).strftime("%d %b %Y")


def start(school, name):
    contacts = "  |  ".join(x for x in (school.address, school.phone, school.email) if x)
    story = [text(school.name, title)]
    if contacts:
        story.append(text(contacts, middle))
    return [*story, Spacer(1, 6), text(name, heading)]


def build(story, size, name):
    file = BytesIO()
    margin = 14 * mm
    SimpleDocTemplate(
        file, pagesize=size, leftMargin=margin, rightMargin=margin, topMargin=margin,
        bottomMargin=margin, title=name,
    ).build(story)
    return file.getvalue()


def receipt_pdf(payment):
    story = start(School.get(), f"Receipt {payment.receipt_number}")
    if payment.reversed_at:
        story.append(text("REVERSED: this receipt is no longer valid", draft))
    elif payment.is_test:
        story.append(text("TEST PAYMENT: no real money was received", draft))
    rows = [("Received for", payment.learner.full_name if payment.learner else "Not matched yet")]
    if payment.learner:
        rows += [
            ("Admission number", payment.learner.admission_number),
            ("Class", payment.learner.classroom or "No class"),
        ]
    rows += [("Amount", money(payment.amount)), ("Paid by", payment.get_method_display())]
    if payment.reference:
        rows.append(("Reference", payment.reference))
    rows.append(("Date", day(payment.paid_at)))
    table = Table([[text(a, small), text(b, bold)] for a, b in rows], colWidths=[38 * mm, None])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE), ("LINEBELOW", (0, 0), (-1, -2), 0.5, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [Spacer(1, 6), table]
    if payment.learner and not payment.reversed_at:
        balance = accounts_for([payment.learner])[payment.learner.id]["balance"]
        words = f"Balance today: {money(balance)}" if balance >= 0 else f"Paid in advance: {money(-balance)}"
        story += [Spacer(1, 8), text(words, bold)]
    story += [Spacer(1, 10), text("Thank you.", body)]
    return build(story, A5, f"Receipt {payment.receipt_number}")


def statement_pdf(learner):
    story = start(School.get(), "Fee Statement")
    room = learner.classroom or "No class"
    story.append(text(f"{learner.full_name}  |  {learner.admission_number}  |  {room}", bold))
    story += [text(f"Printed on {day(timezone.now())}", small), Spacer(1, 8)]
    rows = [[text(h, white) for h in ("Date", "Details", "Charged", "Paid", "Balance")]]
    entries = ledger(learner)
    for e in entries:
        charged = money(e["amount"]) if e["payment"] is None else ""
        paid = money(-e["amount"]) if e["payment"] else ""
        rows.append([text(x) for x in (day(e["date"]), e["text"], charged, paid, money(e["balance"]))])
    balance = entries[-1]["balance"] if entries else 0
    width = A4[0] - 28 * mm
    table = Table(rows, colWidths=[width * x for x in (0.15, 0.37, 0.16, 0.16, 0.16)], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("GRID", (0, 0), (-1, -1), 0.5, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    words = f"To pay: {money(balance)}" if balance > 0 else (
        f"Paid in advance: {money(-balance)}" if balance < 0 else "Nothing to pay. Thank you."
    )
    story += [table, Paragraph(words, heading)]
    return build(story, A4, "Fee statement")
