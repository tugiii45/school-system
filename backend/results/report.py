"""Draws report cards as a PDF, one A4 page for each learner."""

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, KeepTogether, PageBreak, Spacer, Table, TableStyle

from assignments.models import Assignment, Submission
from attendance.models import AttendanceRecord
from attendance.stats import count_statuses, percent_text
from school.models import School, Term
from school.pdf import (
    GREEN,
    LINE,
    MUTED,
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
    middle,
    middle_bold,
    signatures,
    small,
    text,
    tiles,
    white,
    white_middle,
)

from .calc import results_for
from .models import Level, Mark
from .serializers import comments_for

MARGIN = 14 * mm
tiny = ParagraphStyle("tiny", parent=small, fontSize=6.7, leading=9)
head_middle = ParagraphStyle("head_middle", parent=white_middle, fontSize=8, leading=9.5)
# One color for each level, highest first. The words are always next to the color.
LEVEL_COLORS = [colors.HexColor(x) for x in ("#1c8a4d", "#1d63e0", "#d98a00", "#c2293f")]


def level_color(level):
    return LEVEL_COLORS[min(level["position"], len(LEVEL_COLORS)) - 1] if level else MUTED


def score_text(row, exam):
    if exam.id not in row["scores"]:
        return "–"
    percent = row["scores"][exam.id]
    return "Absent" if percent is None else f"{percent}%"


class Bar(Flowable):
    """A small bar that shows a percentage."""

    def __init__(self, percent, color, width):
        super().__init__()
        self.percent, self.color, self.width, self.height = percent or 0, color, width, 5

    def draw(self):
        self.canv.setFillColor(colors.HexColor("#e3e9f3"))
        self.canv.roundRect(0, 0, self.width, self.height, 2.5, stroke=0, fill=1)
        if self.percent:
            self.canv.setFillColor(self.color)
            filled = max(5, self.width * min(self.percent, 100) / 100)
            self.canv.roundRect(0, 0, filled, self.height, 2.5, stroke=0, fill=1)


def rooms_in(learners, term):
    """The class each learner was in when these marks were given, not the class they are in now."""
    marks = Mark.objects.filter(learner__in=learners, sheet__exam__term=term)
    marks = marks.select_related("sheet__classroom__class_teacher").order_by("sheet__updated_at")
    return {m.learner_id: m.sheet.classroom for m in marks}


def build_reports(learners, term, published_only):
    """Returns the PDF, or None when none of the learners has any marks."""
    learners = list(learners)
    exams, results = results_for(learners, term, published_only)
    learners = [x for x in learners if results[x.id]["rows"]]
    if not learners:
        return None

    earlier = Term.objects.filter(end_date__lt=term.start_date).order_by("-end_date").first()
    # Always the published marks: the last report card the parent has seen.
    before = results_for(learners, earlier, True)[1] if earlier else {}
    shared = {
        "school": School.get(), "term": term, "exams": exams, "earlier": earlier,
        "levels": list(Level.objects.all()),
        "next_term": Term.objects.filter(
            start_date__gt=max(term.end_date, timezone.localdate())).order_by("start_date").first(),
        # Teachers change, so their names are only right on this term's report card.
        "is_newest": not Term.objects.filter(
            start_date__gt=term.start_date, start_date__lte=timezone.localdate()).exists(),
    }
    comments, rooms = comments_for(learners, term), rooms_in(learners, term)

    def story():
        pieces = []
        for learner in learners:
            if pieces:
                pieces.append(PageBreak())
            pieces += one_report(
                learner, rooms[learner.id], results[learner.id], before.get(learner.id),
                comments[learner.id], **shared)
        return pieces

    return build(story, A4, f"Report card, {term}", shared["school"], MARGIN)


def person(user):
    return (user.get_full_name() or user.username) if user else ""


def one_report(
    learner, room, result, before, comment, school, term, exams, earlier, levels, next_term, is_newest
):
    width = A4[0] - 2 * MARGIN
    draft = any(not e.is_published for e in exams)
    class_teacher = person(room.class_teacher) if is_newest else ""
    story = [
        PageMarks(
            f"Report card for {learner.full_name}, {learner.admission_number}, {term}",
            "DRAFT" if draft else ""),
        *letterhead(school, "REPORT CARD", str(term), width),
        Spacer(1, 6),
    ]
    details = [
        ("Name", learner.full_name), ("Adm. no.", learner.admission_number),
        ("Class", room), ("KEMIS no.", learner.kemis_number),
        ("Gender", learner.get_gender_display()),
    ]
    if class_teacher:
        details.append(("Class teacher", class_teacher))
    story.append(facts(details, width))

    level = result["level"]
    summary = [("Overall average", percent(result["average"]), level_color(level)),
               ("Level", level["name"] if level else "–", level_color(level))]
    if before and before["average"] is not None and result["average"] is not None:
        summary.append((f"Since {earlier}", *change(result["average"] - before["average"])))
    summary.append(("Subjects", str(len(result["rows"]))))
    story += [Spacer(1, 7), tiles(summary, width), text("Results by subject", heading)]
    story.append(results_table(result, before, room, exams, earlier, is_newest, width))

    key, top = [], 100
    for i, x in enumerate(levels):
        key.append([Bar(100, LEVEL_COLORS[min(i, 3)], 8), text(f"{x.code}  {x.name}: {x.min_percent}–{top}%", tiny)])
        top = x.min_percent - 1
    row = Table([[cell for pair in key for cell in pair]], colWidths=[12, width / len(key) - 12] * len(key))
    row.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(row)

    story += [*attendance(learner, term, width), *homework(learner, room, term, width)]

    end = [text("Comments", heading), comments_table(comment, class_teacher, width)]
    if next_term:
        end += [Spacer(1, 6), text(
            f"{next_term} starts on {day(next_term.start_date)} and ends on {day(next_term.end_date)}.",
            bold)]
    end += [Spacer(1, 34), signatures(
        ["Class teacher", "Head teacher and school stamp", "Parent or guardian"], width)]
    story.append(KeepTogether(end))
    return story


def percent(value):
    return "–" if value is None else f"{value}%"


def change(points):
    """How to show a rise or a fall: ("+5 points", green)."""
    if points == 0:
        return "No change", MUTED
    unit = "point" if abs(points) == 1 else "points"
    return f"{points:+d} {unit}", GREEN if points > 0 else RED


def results_table(result, before, room, exams, earlier, is_newest, width):
    old = {r["subject"]: r["average"] for r in before["rows"]} if before else {}
    # With many columns there is only room for the level's letters. The key explains them.
    crowded = len(exams) + bool(old) > 2
    several = len(exams) > 1  # with one exam, an average would only repeat it
    teachers = {
        x.subject.name: person(x.teacher)
        for x in room.subject_teachers.select_related("subject", "teacher")
    } if is_newest else {}

    head = [text("Subject", white), *[text(e.name, head_middle) for e in exams]]
    shares = [0.25 if crowded else 0.23, *[0.11 if len(exams) < 4 else 0.33 / len(exams)] * len(exams)]
    if several:
        head.append(text("Average", head_middle))
        shares.append(0.11)
    head.append(text("Score", white))
    shares.append(0.13)
    if old:
        head.append(text(str(earlier).split(",")[0], head_middle))
        shares.append(0.09)
    head.append(text("Level", white))
    shares.append(0.08 if crowded else 0.21)
    if teachers:
        head.append(text("Teacher", white))
        shares.append(0.18)
    widths = [width * x / sum(shares) for x in shares]
    bar_width = widths[head_index(head, "Score")] - 14

    rows = [head]
    for r in result["rows"]:
        color = level_color(r["level"])
        cells = [text(r["subject"], bold), *[text(score_text(r, e), middle) for e in exams]]
        if several:
            cells.append(text(percent(r["average"]), middle_bold))
        cells.append(Bar(r["average"], color, bar_width))
        if old:
            cells.append(text(percent(old.get(r["subject"])), middle))
        cells.append(text(
            r["level"]["code" if crowded else "name"] if r["level"] else "–",
            ParagraphStyle("level", parent=bold, fontSize=8.5, leading=10.5, textColor=color)))
        if teachers:
            cells.append(text(teachers.get(r["subject"]) or person(room.class_teacher) or "–", small))
        rows.append(cells)
    return grid(rows, widths, tight=len(rows) > 11)


def head_index(head, word):
    return next(i for i, cell in enumerate(head) if cell.text == word)


def attendance(learner, term, width):
    days = count_statuses(AttendanceRecord.objects.filter(
        learner=learner, date__range=(term.start_date, term.end_date)))
    total = sum(days.values())
    if not total:
        return [text("Attendance", heading), text("No attendance recorded this term.")]
    return [text("Attendance", heading), tiles([
        ("Days marked", str(total)), ("On time", str(days["present"])), ("Late", str(days["late"])),
        ("Absent", str(days["absent"])), ("Excused", str(days["excused"])),
        ("At school", percent_text(days)),
    ], width)]


def homework(learner, room, term, width):
    """Homework that was due this term, in the class the learner was in."""
    joined = learner.in_class_since if learner.classroom_id == room.id else learner.admitted_on
    work = Assignment.objects.filter(
        classroom=room, due_date__gte=max(term.start_date, joined),
        due_date__lte=term.end_date, due_date__lt=timezone.localdate(),
    )
    total = work.count()
    if not total:
        return []
    done = list(Submission.objects.filter(learner=learner, assignment__in=work).select_related("assignment"))
    scores = [100 * s.score / s.assignment.max_marks for s in done
              if s.score is not None and s.assignment.max_marks]
    average = f"{round(sum(scores) / len(scores))}%" if scores else "–"
    return [text("Homework", heading), tiles([
        ("Set", str(total)), ("Handed in", str(len(done))),
        ("On time", str(sum(not s.is_late for s in done))),
        ("Not handed in", str(total - len(done))), ("Average mark", average),
    ], width)]


def comments_table(comment, class_teacher, width):
    rows = [
        [text(label, small), text(words) if words else Lines(width * 0.72)]
        for label, words in (
            (f"Class teacher{f', {class_teacher}' if class_teacher else ''}", comment["teacher_comment"]),
            ("Head teacher", comment["head_comment"]),
        )
    ]
    table = Table(rows, colWidths=[width * 0.24, width * 0.76])
    table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LINEBELOW", (0, 0), (-1, 0), 0.6, LINE),
        ("BACKGROUND", (0, 0), (0, -1), PALE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return table


class Lines(Flowable):
    """Two dotted lines, to write a comment by hand."""

    def __init__(self, width):
        super().__init__()
        self.width, self.height = width, 30

    def draw(self):
        self.canv.setStrokeColor(MUTED)
        self.canv.setDash(1, 2)
        for y in (2, 18):
            self.canv.line(0, y, self.width, y)
