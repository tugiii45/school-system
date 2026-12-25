"""Fills the timetable of the demo school, so that no teacher is in two places."""

import random

from school.management import demo_content as content
from school.models import Classroom, Subject
from timetable.models import Lesson, Period
from timetable.views import make_example_day
from timetable.week import Teachers, bookings

LITTLE_ONES = (
    "Language Activities", "Mathematical Activities", "Creative Activities",
    "Environmental Activities", "Outdoor Play",
)
EXTRA = ("Library", "Clubs", "Private Study", "Games", "Life Skills")  # when every teacher is busy


def fill_demo_timetable(prefix):
    """Only for demo classes without lessons. Returns how many classes it filled."""
    if not Period.objects.exists():
        make_example_day()
    slots = [p for p in Period.objects.filter(is_break=False)]
    if not slots:
        return 0
    rooms = list(
        Classroom.objects.filter(learners__admission_number__startswith=prefix, lessons__isnull=True)
        .distinct())
    ids = {s.name: s.id for s in Subject.objects.all()}
    rng, teachers = random.Random(7), Teachers()
    taken = {(t, day, period) for t, day, period in bookings(teachers)}
    new = []
    fixed = {(1, slots[0].id): "Assembly", (5, slots[-1].id): "Games"}
    places = [(day, p.id) for day in range(1, 6) for p in slots if (day, p.id) not in fixed]
    left = {}
    for room in rooms:
        for (day, period), title in fixed.items():
            if room.grade > 0 or title == "Assembly":
                new.append(Lesson(classroom=room, day=day, period_id=period, title=title))
        names = content.LOWER if room.grade < 4 else content.UPPER if room.grade < 7 else content.JUNIOR
        # Someone who teaches many classes can't give each of them many lessons.
        left[room.id] = {}
        for name in names if room.grade > 0 else ():
            own = teachers.of(room.id, ids[name]) == room.class_teacher
            left[room.id][name] = 7 if own else 3
    for day, period in sorted(places, key=lambda x: (x[1], x[0])):
        for room in rng.sample(rooms, len(rooms)):
            if room.grade < 1:
                if period in [p.id for p in slots[:6]]:
                    new.append(Lesson(classroom=room, day=day, period_id=period,
                                      title=LITTLE_ONES[(day + period) % len(LITTLE_ONES)]))
                continue
            today = [x.subject_id for x in new if x.classroom_id == room.id and x.day == day]
            free = [
                n for n, more in left[room.id].items()
                if more and today.count(ids[n]) < 2
                and (teachers.of(room.id, ids[n]).id, day, period) not in taken
            ]
            if not free:
                title = EXTRA[(day + period) % len(EXTRA)]
                new.append(Lesson(classroom=room, day=day, period_id=period, title=title))
                continue
            # First what is not done yet today, then what still needs the most lessons.
            name = min(free, key=lambda n: (today.count(ids[n]), -left[room.id][n], rng.random()))
            left[room.id][name] -= 1
            taken.add((teachers.of(room.id, ids[name]).id, day, period))
            new.append(Lesson(classroom=room, day=day, period_id=period, subject_id=ids[name]))
    Lesson.objects.bulk_create(new)
    return len(rooms)
