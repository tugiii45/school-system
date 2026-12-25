"""The timetable on paper: days down the side, times along the top, one page each."""

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Spacer, Table, TableStyle

from school.models import School, Term
from school.pdf import (
    BLUE,
    LINE,
    MUTED,
    NAVY,
    PALE,
    PageMarks,
    build,
    letterhead,
    middle,
    middle_bold,
    text,
    white_middle,
)

from .models import Lesson

SIZE = landscape(A4)
WIDTH = SIZE[0] - 28 * mm


def week_table(week):
    periods = week["periods"]
    count = sum(not p["is_break"] for p in periods)
    side, short = 20 * mm, 13 * mm
    lesson = (WIDTH - side - short * (len(periods) - count)) / max(1, count)
    points = 9 if count <= 8 else 7.5 if count <= 11 else 6.5
    name = ParagraphStyle("name", parent=middle_bold, fontSize=points, leading=points + 2)
    note = ParagraphStyle(
        "note", parent=middle, fontSize=points - 1.5, leading=points + 0.5, textColor=MUTED)
    head = ParagraphStyle("head", parent=white_middle, fontSize=points - 0.5, leading=points + 2)
    head_time = ParagraphStyle("time", parent=head, fontName="Helvetica", fontSize=points - 2)
    day_style = ParagraphStyle("day", parent=middle_bold, fontSize=9, textColor=NAVY)

    cells = {}
    for x in week["lessons"]:
        cell = cells.setdefault((x["day"], x["period"]), [])
        cell.append(text(x["name"], name))
        if x["note"]:
            cell.append(text(x["note"], note))
    rows = [[""] + [
        [text(p["name"], head), text(f"{p['start']} {p['end']}" if p["is_break"]
                                     else f"{p['start']} - {p['end']}", head_time)]
        for p in periods
    ]]
    for day, label in Lesson.Day.choices:
        rows.append([text(label, day_style)] + [cells.get((day, p["id"]), "") for p in periods])

    table = Table(
        rows, colWidths=[side] + [short if p["is_break"] else lesson for p in periods],
        rowHeights=[None] + [23 * mm] * 5)
    look = [
        ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("GRID", (0, 0), (-1, -1), 0.6, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 1), (0, -1), PALE),
        ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
    ]
    for i, p in enumerate(periods, start=1):
        if p["is_break"]:
            look += [("SPAN", (i, 1), (i, -1)), ("BACKGROUND", (i, 1), (i, -1), colors.HexColor("#f0f3f8"))]
    table.setStyle(TableStyle(look))
    return table


def timetable_pdf(pages):
    """pages: [(title, week)]. Returns None when there is nothing to print."""
    if not pages or not pages[0][1]["periods"]:
        return None
    school, term = School.get(), Term.current()

    def story():
        parts = []
        for i, (title, week) in enumerate(pages):
            if i:
                parts.append(PageBreak())
            parts += [
                PageMarks(f"{school.name}: {title}"),
                *letterhead(school, title, str(term) if term else "", WIDTH),
                Spacer(1, 4 * mm), week_table(week),
            ]
        return parts

    return build(story, SIZE, pages[0][0] if len(pages) == 1 else "Timetables", school)
