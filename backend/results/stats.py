"""Results on the dashboard."""

from school.models import Learner

from .calc import latest_term, results_for, share_by_level


def overview(learners):
    """Staff see marks as they come in, before they are published."""
    learners = list(learners)
    term = latest_term(learners, published_only=False)
    if not term:
        return None, []
    results = results_for(learners, term, published_only=False)[1]
    return term, [r["level"] for r in results.values() if r["level"]]


def school_results():
    _, levels = overview(Learner.objects.filter(status="active"))
    return {"performance": share_by_level(levels)}


def class_results(teacher):
    term, levels = overview(
        Learner.objects.filter(classroom__class_teacher=teacher, status="active")
    )
    low = sum(1 for level in levels if level["position"] == 4)
    return {
        "performance": share_by_level(levels),
        "need_support": {
            "value": str(low) if levels else "–",
            "note": "In the lowest level" if levels else "No marks yet",
        },
    }


def parent_results(parent):
    children = list(Learner.objects.filter(guardianships__parent=parent))
    term = latest_term(children, published_only=True)
    if not term:
        return {
            "average": {"value": "–", "note": "No results yet"}, "performance": [], "results": [],
        }
    exams, results = results_for(children, term, published_only=True)
    with_results = [c for c in children if results[c.id]["average"] is not None]
    newest = exams[-1]
    rows = [
        {
            "child": c.first_name,
            "subject": row["subject"],
            "exam": newest.name,
            "percent": row["scores"][newest.id],
            "average": row["average"],
            "level": row["level"],
        }
        for c in children
        for row in results[c.id]["rows"]
        if row["scores"].get(newest.id) is not None
    ]
    names = ", ".join(c.first_name for c in with_results)
    return {
        "average": {
            "value": ", ".join(f"{results[c.id]['average']}%" for c in with_results) or "–",
            "note": names if len(with_results) > 1 else str(term),
        },
        "performance": share_by_level([r["level"] for x in results.values() for r in x["rows"]]),
        "results": rows[:6],
    }
