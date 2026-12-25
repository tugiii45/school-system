"""Works out who teaches what, and when. Every page and PDF uses these."""

from collections import defaultdict

from school.models import Classroom, SubjectTeacher
from school.serializers import person_name

from .models import Lesson, Period


class Teachers:
    """Who teaches a subject in a class: the subject teacher, or else the class teacher."""

    def __init__(self):
        self.class_teacher = {
            c.id: c.class_teacher for c in Classroom.objects.select_related("class_teacher")
        }
        self.subject_teacher = {
            (s.classroom_id, s.subject_id): s.teacher
            for s in SubjectTeacher.objects.select_related("teacher")
        }

    def of(self, classroom_id, subject_id):
        if not subject_id:
            return None  # Assembly, Games and so on: nobody is booked
        return (
            self.subject_teacher.get((classroom_id, subject_id))
            or self.class_teacher.get(classroom_id)
        )


def all_lessons():
    # A period that became a break keeps no lessons, see PeriodSerializer.
    return Lesson.objects.select_related("subject", "classroom", "period")


def period_data(period):
    return {
        "id": period.id, "name": period.name, "start": f"{period.start:%H:%M}",
        "end": f"{period.end:%H:%M}", "is_break": period.is_break,
    }


def periods():
    return [period_data(p) for p in Period.objects.all()]


def class_week(classroom, teachers=None):
    teachers = teachers or Teachers()
    return {
        "periods": periods(),
        "lessons": [
            {
                "day": x.day, "period": x.period_id, "name": x.name,
                "note": person_name(teachers.of(classroom.id, x.subject_id)),
            }
            for x in all_lessons().filter(classroom=classroom)
        ],
    }


def teacher_week(teacher, teachers=None):
    teachers = teachers or Teachers()
    return {
        "periods": periods(),
        "lessons": [
            {"day": x.day, "period": x.period_id, "name": x.name, "note": str(x.classroom)}
            for x in all_lessons()
            if teachers.of(x.classroom_id, x.subject_id) == teacher
        ],
    }


def bookings(teachers, without=None):
    """{(teacher, day, period): [lessons]} for the whole school, or without one class."""
    found = defaultdict(list)
    for lesson in all_lessons():
        teacher = teachers.of(lesson.classroom_id, lesson.subject_id)
        if teacher and lesson.classroom_id != without:
            found[(teacher.id, lesson.day, lesson.period_id)].append(lesson)
    return found


def clashes(teachers):
    """Every teacher who is in two classes at the same time."""
    people = {
        t.id: t for t in (*teachers.class_teacher.values(), *teachers.subject_teacher.values()) if t
    }
    return [
        {
            "teacher": person_name(people[teacher]), "day": lessons[0].get_day_display(),
            "period": lessons[0].period.name,
            "classes": [f"{x.classroom} ({x.name})" for x in lessons],
        }
        for (teacher, _, _), lessons in bookings(teachers).items() if len(lessons) > 1
    ]
