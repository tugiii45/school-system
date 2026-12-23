"""Attendance sums, used by the dashboard and the attendance pages."""

from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from school.models import Classroom, Learner, Term

from .models import AttendanceRecord

STATUSES = AttendanceRecord.Status.values
ALERT_DAYS = 3  # how many days an absence stays on the parent's dashboard


def count_statuses(records):
    """Returns for example {"present": 30, "late": 2, "absent": 1, "excused": 0}."""
    return records.aggregate(**{s: Count("id", filter=Q(status=s)) for s in STATUSES})


def percent(counts):
    """Late still counts as being at school. Returns None when nothing is marked."""
    total = sum(counts.values())
    return round(100 * (counts["present"] + counts["late"]) / total) if total else None


def percent_text(counts):
    value = percent(counts)
    return "–" if value is None else f"{value}%"


def current_period():
    """This term, or the last 90 days during the holidays."""
    term = Term.current()
    if term:
        return term.start_date, "This term"
    return timezone.localdate() - timedelta(days=90), "Last 90 days"


def school_today():
    records = AttendanceRecord.objects.filter(date=timezone.localdate())
    marked = records.values("classroom").distinct().count()
    # A class with no learners has nothing to mark.
    classes = Classroom.objects.filter(learners__status="active").distinct().count()
    return {"value": percent_text(count_statuses(records)), "note": f"{marked} of {classes} classes in"}


def teacher_today(teacher):
    records = AttendanceRecord.objects.filter(
        date=timezone.localdate(), classroom__class_teacher=teacher
    )
    counts = count_statuses(records)
    if not sum(counts.values()):
        return {"value": "–", "note": "Not marked yet"}
    away = counts["absent"] + counts["excused"]
    return {"value": str(counts["present"] + counts["late"]), "note": f"{away} away"}


def parent_summary(parent):
    children = Learner.objects.filter(guardianships__parent=parent)
    records = AttendanceRecord.objects.filter(learner__in=children)
    start, label = current_period()
    today = timezone.localdate()
    alerts = records.filter(
        status="absent", date__gt=today - timedelta(days=ALERT_DAYS), date__lte=today
    ).select_related("learner")
    return {
        "attendance": {
            "value": percent_text(count_statuses(records.filter(date__gte=start))),
            "note": label,
        },
        "absences": [
            {"id": r.id, "name": r.learner.full_name, "date": r.date, "note": r.note}
            for r in alerts
        ],
    }
