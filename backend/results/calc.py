"""All the sums for results. Report cards, pages and the dashboard all use these.

A subject's average is the average of its exams in the term, each counting equally.
The overall average is the average of the subjects. Exams a learner was absent for
are left out, they don't count as 0.
"""

from collections import defaultdict

from .models import Exam, Level, Mark


def whole(number):
    """Rounds the way people expect: 74.5 becomes 75."""
    return None if number is None else int(number + 0.5)


def mean(numbers):
    return sum(numbers) / len(numbers) if numbers else None


def level_for(percent, levels):
    """The level for a whole percentage. Levels come highest first."""
    if percent is None:
        return None
    level = next((x for x in levels if percent >= x.min_percent), levels[-1])
    return {"code": level.code, "name": level.name, "position": level.position}


def latest_term(learners, published_only):
    """The newest term in which any of these learners has marks."""
    exams = Exam.objects.filter(sheets__marks__learner__in=learners)
    if published_only:
        exams = exams.filter(is_published=True)
    exam = exams.select_related("term").order_by("-term__start_date").first()
    return exam.term if exam else None


def results_for(learners, term, published_only):
    """Returns (exams, {learner id: results}) for one term."""
    marks = Mark.objects.filter(learner__in=learners, sheet__exam__term=term)
    if published_only:
        marks = marks.filter(sheet__exam__is_published=True)
    marks = marks.select_related("sheet__exam", "sheet__subject").order_by("sheet__updated_at")

    levels = list(Level.objects.all())
    exams = {}
    table = defaultdict(lambda: defaultdict(dict))  # learner, then subject, then exam
    for mark in marks:
        sheet = mark.sheet
        exams[sheet.exam_id] = sheet.exam
        percent = None if mark.score is None else 100 * float(mark.score) / sheet.out_of
        table[mark.learner_id][sheet.subject.name][sheet.exam_id] = percent

    results = {}
    for learner in learners:
        rows, averages = [], []
        for subject, scores in sorted(table[learner.id].items()):
            average = mean([p for p in scores.values() if p is not None])
            if average is not None:
                averages.append(average)
            rows.append({
                "subject": subject,
                # A missing exam has no entry. None means absent.
                "scores": {exam: whole(p) for exam, p in scores.items()},
                "average": whole(average),
                "level": level_for(whole(average), levels),
            })
        overall = whole(mean(averages))
        results[learner.id] = {
            "rows": rows, "average": overall, "level": level_for(overall, levels),
        }
    return sorted(exams.values(), key=lambda e: e.id), results


def share_by_level(found):
    """Turns a list of levels into percentages that always add up to exactly 100."""
    levels = list(Level.objects.all())
    counts = [sum(1 for f in found if f and f["position"] == x.position) for x in levels]
    total = sum(counts)
    if not total:
        return []
    exact = [100 * c / total for c in counts]
    shares = [int(e) for e in exact]
    # Give the points lost by rounding down to the largest leftovers.
    order = sorted(range(len(exact)), key=lambda i: exact[i] - shares[i], reverse=True)
    for i in order[: 100 - sum(shares)]:
        shares[i] += 1
    return [{"label": x.name, "percent": s} for x, s in zip(levels, shares)]
