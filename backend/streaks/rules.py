"""The homework streak: how many assignments in a row were handed in on time.

Going through a learner's assignments from the oldest due date to the newest:

    handed in on time        the streak grows by 1
    not due yet              skipped
    excused                  skipped (by the teacher, or marked Excused that day)
    late or missing          uses a freeze if there is one, or the streak goes back to 0

A freeze keeps the streak as it is. It is used by itself, and only when there is a
streak to save. It counts assignments, not days, so weekends and holidays can't hurt.
"""

from collections import defaultdict

from django.utils import timezone

from assignments.models import Assignment, Submission
from attendance.models import AttendanceRecord
from school.models import Term

from .models import BestStreak, Excuse

FREEZES_PER_TERM = 2
BADGES = (3, 5, 10, 20, 30, 50, 100)


def period_of(date, terms):
    """The term a day is in. All days outside terms in one year share one period."""
    for term in terms:
        if term.start_date <= date <= term.end_date:
            return f"term {term.id}"
    return f"holidays {date.year}"


def work_out(items, terms, today):
    """The rules above. Items are (assignment, on_time, handed_in, excused), oldest first."""
    current = best = 0
    freezes_used = defaultdict(int)
    history = []
    for assignment, on_time, handed_in, excused in items:
        if on_time:
            current += 1
            best = max(best, current)
            result = "on_time"
        elif excused:
            result = "excused"
        elif not handed_in and assignment.due_date >= today:
            continue
        else:
            period = period_of(assignment.due_date, terms)
            if current and freezes_used[period] < FREEZES_PER_TERM:
                freezes_used[period] += 1
                result = "freeze"
            else:
                current = 0
                result = "missed"
        history.append({"title": assignment.title, "due_date": assignment.due_date, "result": result})
    left = FREEZES_PER_TERM - freezes_used[period_of(today, terms)]
    return {"current": current, "best": best, "freezes_left": left, "history": history}


def streaks_for(learners):
    """Returns {learner id: streak}. Reads everything at once, so a whole class is quick."""
    learners = list(learners)
    today = timezone.localdate()
    terms = list(Term.objects.all())

    by_class = defaultdict(list)
    classrooms = {x.classroom_id for x in learners}
    for a in Assignment.objects.filter(classroom__in=classrooms).order_by("due_date", "id"):
        by_class[a.classroom_id].append(a)

    submitted = {}
    for s in Submission.objects.filter(learner__in=learners).select_related("assignment"):
        submitted[s.learner_id, s.assignment_id] = s
    excuses = set(
        Excuse.objects.filter(learner__in=learners).values_list("learner", "assignment")
    )
    days_excused = set(
        AttendanceRecord.objects.filter(learner__in=learners, status="excused").values_list(
            "learner", "date"
        )
    )
    saved_best = dict(BestStreak.objects.filter(learner__in=learners).values_list("learner", "length"))

    result = {}
    for learner in learners:
        items = []
        for a in by_class[learner.classroom_id]:
            if a.due_date < learner.in_class_since:
                continue
            s = submitted.get((learner.id, a.id))
            excused = (learner.id, a.id) in excuses or (learner.id, a.due_date) in days_excused
            items.append((a, bool(s and not s.is_late), bool(s), excused))
        streak = work_out(items, terms, today)
        best = max(streak["best"], saved_best.get(learner.id, 0))
        result[learner.id] = {
            "current": streak["current"],
            "best": best,
            "freezes_left": streak["freezes_left"],
            "badges": [b for b in BADGES if b <= best],
            "next_badge": next((b for b in BADGES if b > best), None),
            "history": streak["history"][:-11:-1],  # the last 10, newest first
        }
    return result


def streak_for(learner):
    return streaks_for([learner])[learner.id]


def save_best(learner):
    """Call this whenever a streak may have grown."""
    best = streak_for(learner)["best"]
    record, _ = BestStreak.objects.get_or_create(learner=learner)
    if best > record.length:
        if any(record.length < badge <= best for badge in BADGES):
            record.badge_on = timezone.localdate()
        record.length = best
        record.save()


def excused_assignments(learner):
    """Ids of the assignments one learner is excused from."""
    by_teacher = set(learner.excuses.values_list("assignment", flat=True))
    days = learner.attendance.filter(status="excused").values("date")
    by_register = Assignment.for_learner(learner).filter(due_date__in=days)
    return by_teacher | set(by_register.values_list("id", flat=True))


def excused_learners(assignment, learners):
    """Ids of the learners who are excused from one assignment."""
    by_teacher = set(assignment.excuses.values_list("learner", flat=True))
    by_register = AttendanceRecord.objects.filter(
        learner__in=learners, date=assignment.due_date, status="excused"
    )
    return by_teacher | set(by_register.values_list("learner", flat=True))
