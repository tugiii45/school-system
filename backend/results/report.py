"""Draws report cards as a PDF, one A4 page for each learner."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from attendance.models import AttendanceRecord
from attendance.stats import count_statuses
from school.models import School

from .calc import results_for
from .models import Level
from .serializers import comments_for

BLUE = colors.HexColor("#1d63e0")
PALE = colors.HexColor("#e6effe")
LINE = colors.HexColor("#c5cede")

body = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=14)
bold = ParagraphStyle("bold", parent=body, fontName="Helvetica-Bold")
white = ParagraphStyle("white", parent=bold, textColor=colors.white)
small = ParagraphStyle("small", parent=body, fontSize=9, leading=12, textColor=colors.HexColor("#5b6780"))
title = ParagraphStyle("title", parent=bold, fontSize=19, leading=23, alignment=TA_CENTER, textColor=BLUE)
middle = ParagraphStyle("middle", parent=body, alignment=TA_CENTER)
heading = ParagraphStyle("heading", parent=bold, fontSize=12, leading=16, spaceBefore=10, spaceAfter=5)
draft = ParagraphStyle("draft", parent=bold, alignment=TA_CENTER, textColor=colors.HexColor("#bf2438"))


def text(value, style=body):
    return Paragraph(escape(str(value)), style)  # escape: names and comments are plain text


def score_text(row, exam):
    if exam.id not in row["scores"]:
        return "–"
    percent = row["scores"][exam.id]
    return "Absent" if percent is None else f"{percent}%"


def build_reports(learners, term, published_only):
    """Returns the PDF, or None when none of the learners has any marks."""
    learners = list(learners)
    exams, results = results_for(learners, term, published_only)
    learners = [x for x in learners if results[x.id]["rows"]]
    if not learners:
        return None
    school, levels, comments = School.get(), list(Level.objects.all()), comments_for(learners, term)

    file = BytesIO()
    page = SimpleDocTemplate(
        file, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm,
        bottomMargin=15 * mm, title=f"Report card, {term}", author=school.name,
    )
    story = []
    for learner in learners:
        if story:
            story.append(PageBreak())
        story += one_report(
            learner, term, exams, results[learner.id], comments[learner.id], school, levels, page.width
        )
    page.build(story)
    return file.getvalue()


def one_report(learner, term, exams, result, comment, school, levels, width):
    contacts = "  |  ".join(x for x in (school.address, school.phone, school.email) if x)
    story = [text(school.name, title)]
    if contacts:
        story.append(text(contacts, middle))
    story.append(text(f"Report Card, {term}", ParagraphStyle("sub", parent=heading, alignment=TA_CENTER)))
    if any(not e.is_published for e in exams):
        story.append(text("DRAFT: these results are not published yet", draft))
    story.append(Spacer(1, 8))

    details = Table(
        [
            [text("Name", small), text(learner.full_name, bold), text("Admission number", small), text(learner.admission_number, bold)],
            [text("Class", small), text(learner.classroom or "No class", bold), text("KEMIS number", small), text(learner.kemis_number or "–", bold)],
        ],
        colWidths=[width * x for x in (0.12, 0.42, 0.22, 0.24)],
    )
    details.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PALE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [details, text("Results", heading)]

    # With one exam, an average column would only repeat it.
    several = len(exams) > 1
    head = ["Subject", *[e.name for e in exams], *(["Average"] if several else []), "Level"]
    rows = [[text(h, white) for h in head]]
    for row in result["rows"]:
        average = "–" if row["average"] is None else f"{row['average']}%"
        rows.append([
            text(row["subject"]),
            *[text(score_text(row, e)) for e in exams],
            *([text(average, bold)] if several else []),
            text(row["level"]["name"] if row["level"] else "–"),
        ])
    overall = "–" if result["average"] is None else f"{result['average']}%"
    blanks = [""] * (len(exams) - (0 if several else 1))
    rows.append([
        text("Overall average", bold), *blanks, text(overall, bold),
        text(result["level"]["name"] if result["level"] else "–", bold),
    ])
    middle_width = width * 0.42 / (len(head) - 2)
    table = Table(rows, colWidths=[width * 0.3, *[middle_width] * (len(head) - 2), width * 0.28], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("BACKGROUND", (0, -1), (-1, -1), PALE),
        ("GRID", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [table, Spacer(1, 6)]

    key, top = [], 100
    for level in levels:
        words = f"{level.name}: {level.min_percent} to {top}%"
        key.append(words.replace(" ", "\xa0"))  # keeps each level on one line
        top = level.min_percent - 1
    story.append(text("  |  ".join(key), small))

    days = count_statuses(AttendanceRecord.objects.filter(
        learner=learner, date__range=(term.start_date, term.end_date)
    ))
    total = sum(days.values())
    story.append(text("Attendance", heading))
    story.append(text(
        f"At school {days['present'] + days['late']} of {total} days marked "
        f"({days['late']} late, {days['absent']} absent, {days['excused']} excused)."
        if total else "No attendance recorded this term."
    ))

    for label, words, signer in (
        ("Class teacher's comment", comment["teacher_comment"], "Class teacher"),
        ("Head teacher's comment", comment["head_comment"], "Head teacher"),
    ):
        story.append(text(label, heading))
        story.append(text(words or "." * 110))
        story.append(Spacer(1, 12))
        story.append(text(f"{signer}'s signature: {'.' * 45}   Date: {'.' * 25}", small))
    return story
