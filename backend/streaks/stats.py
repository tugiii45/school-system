"""Streak figures for the dashboard."""

from datetime import timedelta

from django.utils import timezone

from school.models import Learner

from .models import BestStreak
from .rules import BADGES, streaks_for

GOING_WELL = 3
NEWS_DAYS = 7  # how long a new badge stays on the parent's dashboard


def teacher_streaks(teacher):
    learners = Learner.objects.filter(classroom__class_teacher=teacher, status="active")
    count = sum(s["current"] >= GOING_WELL for s in streaks_for(learners).values())
    return {"value": str(count), "note": f"{GOING_WELL} or more in a row"}


def parent_streaks(parent):
    children = list(Learner.objects.filter(guardianships__parent=parent, status="active"))
    if not children:
        return {"value": "–", "note": "On time in a row"}
    streaks = streaks_for(children)
    value = ", ".join(str(streaks[c.id]["current"]) for c in children)
    names = ", ".join(c.first_name for c in children)
    return {"value": value, "note": names if len(children) > 1 else "On time in a row"}


def parent_badges(parent):
    """Badges the parent's children earned in the last few days."""
    records = BestStreak.objects.filter(
        learner__guardianships__parent=parent,
        learner__status="active",
        badge_on__gt=timezone.localdate() - timedelta(days=NEWS_DAYS),
    ).select_related("learner")
    return [
        {
            "id": r.learner_id,
            "name": r.learner.first_name,
            "badge": max(b for b in BADGES if b <= r.length),
            "date": r.badge_on,
        }
        for r in records
    ]
