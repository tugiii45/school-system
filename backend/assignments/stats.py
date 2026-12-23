"""Homework figures for the dashboard."""

from django.db.models import Exists, OuterRef
from django.utils import timezone

from school.models import Learner
from streaks.rules import excused_assignments

from .models import Assignment, Submission


def teacher_to_mark(teacher):
    work = Submission.objects.filter(
        assignment__in=Assignment.managed_by(teacher)
    ).select_related("assignment__subject", "learner")
    return {
        "to_mark": {
            "value": str(work.filter(marked_at__isnull=True).count()),
            "note": "Submissions",
        },
        "submissions": [
            {
                "id": s.id,
                "learner": s.learner.full_name,
                "title": s.assignment.title,
                "subject": s.assignment.subject.name,
                "status": "Marked" if s.marked_at else "Late" if s.is_late else "On time",
                "submitted_at": s.submitted_at,
            }
            for s in work[:5]
        ],
    }


def not_handed_in(learner):
    done = Submission.objects.filter(assignment=OuterRef("pk"), learner=learner)
    return Assignment.for_learner(learner).filter(~Exists(done))


def parent_due(parent):
    today = timezone.localdate()
    due = overdue = 0
    for child in Learner.objects.filter(guardianships__parent=parent, status="active"):
        waiting = not_handed_in(child).exclude(id__in=excused_assignments(child))
        due += waiting.filter(due_date__gte=today).count()
        overdue += waiting.filter(due_date__lt=today).count()
    return {"value": str(due), "note": f"{overdue} overdue" if overdue else "Nothing overdue"}
