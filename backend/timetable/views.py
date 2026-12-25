from datetime import time

from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import RolePermission
from results.views import send_pdf
from school.models import Classroom, Learner, School, Subject
from school.serializers import person_name
from students.views import StudentView

from .documents import timetable_pdf
from .models import Lesson, Period
from .week import Teachers, bookings, class_week, clashes, periods, teacher_week

# A usual day, to start from. The school changes it on the Lesson times page.
EXAMPLE_DAY = [
    ("Lesson 1", 8, 0, 8, 40), ("Lesson 2", 8, 40, 9, 20), ("Break", 9, 20, 9, 40),
    ("Lesson 3", 9, 40, 10, 20), ("Lesson 4", 10, 20, 11, 0), ("Tea", 11, 0, 11, 30),
    ("Lesson 5", 11, 30, 12, 10), ("Lesson 6", 12, 10, 12, 50), ("Lunch", 12, 50, 14, 0),
    ("Lesson 7", 14, 0, 14, 40), ("Lesson 8", 14, 40, 15, 20),
]


def make_example_day():
    Period.objects.bulk_create(
        Period(school=School.get(), name=name, start=time(a, b), end=time(c, d),
               is_break=not name.startswith("Lesson"))
        for name, a, b, c, d in EXAMPLE_DAY
    )


class PeriodSerializer(serializers.ModelSerializer):
    lesson_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Period
        fields = ("id", "name", "start", "end", "is_break", "lesson_count")

    def validate(self, data):
        start, end = (data.get(n, getattr(self.instance, n, None)) for n in ("start", "end"))
        if end <= start:
            raise serializers.ValidationError("It must end after it starts.")
        others = Period.objects.exclude(pk=self.instance.pk if self.instance else None)
        other = others.filter(start__lt=end, end__gt=start).first()
        if other:
            raise serializers.ValidationError(f"This is at the same time as {other}.")
        if self.instance and data.get("is_break") and self.instance.lessons.exists():
            raise serializers.ValidationError(
                "Classes have lessons at this time. Remove those first, or delete this time.")
        return data


class PeriodViewSet(viewsets.ModelViewSet):
    queryset = Period.objects.annotate(lesson_count=Count("lessons")).order_by("start")
    serializer_class = PeriodSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def perform_create(self, form):
        form.save(school=School.get())

    @action(detail=False, methods=["post"])
    def example(self, request):
        if Period.objects.exists():
            raise ValidationError("There are lesson times already.")
        make_example_day()
        return Response({}, status=201)


class LessonSerializer(serializers.Serializer):
    day = serializers.ChoiceField(choices=Lesson.Day.choices)
    period = serializers.PrimaryKeyRelatedField(queryset=Period.objects.filter(is_break=False))
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.all(), allow_null=True)
    title = serializers.CharField(max_length=40, allow_blank=True, default="")

    def validate(self, data):
        if bool(data["subject"]) == bool(data["title"]):
            raise serializers.ValidationError("Choose a subject, or type something else.")
        return data


class SaveSerializer(serializers.Serializer):
    lessons = LessonSerializer(many=True)
    # The administrator has seen the clashes, for example two streams taught together.
    allow_clashes = serializers.BooleanField(default=False)

    def validate_lessons(self, lessons):
        places = [(x["day"], x["period"]) for x in lessons]
        if len(places) != len(set(places)):
            raise serializers.ValidationError("A class can have one lesson at a time.")
        return lessons


class OverviewView(APIView):
    """How far each class is, who teaches how much, and what needs attention."""

    permission_classes = [RolePermission]
    read_roles = ("admin",)

    def get(self, request):
        teachers = Teachers()
        booked = bookings(teachers)
        count, no_teacher = {}, {}
        for lesson in Lesson.objects.select_related("subject", "classroom"):
            count[lesson.classroom_id] = count.get(lesson.classroom_id, 0) + 1
            if lesson.subject and not teachers.of(lesson.classroom_id, lesson.subject_id):
                no_teacher[(lesson.classroom_id, lesson.subject_id)] = f"{lesson.classroom}: {lesson.name}"
        lessons_of = {}
        for (teacher, _, _), found in booked.items():
            lessons_of[teacher] = lessons_of.get(teacher, 0) + len(found)
        return Response({
            "places": 5 * Period.objects.filter(is_break=False).count(),
            "classes": [
                {"id": c.id, "name": str(c), "lessons": count.get(c.id, 0)}
                for c in Classroom.objects.all()
            ],
            "teachers": [
                {"id": t.id, "name": person_name(t), "lessons": lessons_of.get(t.id, 0)}
                for t in User.objects.filter(role="teacher").order_by("first_name", "last_name")
                if t.is_active or t.id in lessons_of
            ],
            "clashes": clashes(teachers),
            "no_teacher": list(no_teacher.values()),
        })


class ClassView(APIView):
    """The administrator opens and saves the week of one class."""

    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def get(self, request, pk):
        classroom = get_object_or_404(Classroom, pk=pk)
        teachers = Teachers()
        busy = {}
        for (teacher, day, period), found in bookings(teachers, without=pk).items():
            busy.setdefault(teacher, {})[f"{day}-{period}"] = ", ".join(str(x.classroom) for x in found)
        subjects = [(s, teachers.of(pk, s.id)) for s in Subject.objects.all()]
        return Response({
            "id": classroom.id,
            "name": str(classroom),
            "periods": periods(),
            "lessons": [
                {"day": x.day, "period": x.period_id, "subject": x.subject_id, "title": x.title}
                for x in classroom.lessons.all()
            ],
            "subjects": [
                {"id": s.id, "name": s.name, "teacher": t.id if t else None, "teacher_name": person_name(t)}
                for s, t in subjects
            ],
            # When each teacher is with another class, so the page can warn at once.
            "busy": busy,
        })

    def put(self, request, pk):
        classroom = get_object_or_404(Classroom, pk=pk)
        form = SaveSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        lessons = form.validated_data["lessons"]
        with transaction.atomic():
            if not form.validated_data["allow_clashes"]:
                teachers = Teachers()
                booked = bookings(teachers, without=pk)
                for x in lessons:
                    teacher = teachers.of(pk, x["subject"].id if x["subject"] else None)
                    other = booked.get((teacher.id, x["day"], x["period"].id)) if teacher else None
                    if other:
                        day = Lesson.Day(x["day"]).label
                        return Response({"detail": (
                            f"{person_name(teacher)} is already with {other[0].classroom} "
                            f"on {day}, {x['period'].name}.")}, status=409)
            classroom.lessons.all().delete()
            Lesson.objects.bulk_create(Lesson(classroom=classroom, **x) for x in lessons)
        return self.get(request, pk)


class TeacherView(APIView):
    permission_classes = [RolePermission]
    read_roles = ("admin",)

    def get(self, request, pk):
        teacher = get_object_or_404(User, pk=pk, role="teacher")
        return Response(teacher_week(teacher))


class MineView(APIView):
    """A teacher's own week, and the week of the class they are class teacher of."""

    permission_classes = [RolePermission]
    read_roles = ("teacher",)

    def get(self, request):
        teachers = Teachers()
        return Response({
            "mine": teacher_week(request.user, teachers),
            "classes": [
                {"id": c.id, "name": str(c), "week": class_week(c, teachers)}
                for c in Classroom.objects.filter(class_teacher=request.user)
            ],
        })


class ChildrenView(APIView):
    """A parent sees the week of each of their children."""

    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request):
        teachers = Teachers()
        children = Learner.objects.filter(
            guardianships__parent=request.user, status="active").select_related("classroom")
        return Response([
            {
                "id": x.id, "name": x.full_name,
                "classroom": x.classroom_id, "classroom_name": str(x.classroom) if x.classroom else "",
                "week": class_week(x.classroom, teachers) if x.classroom else None,
            }
            for x in children
        ])


class MyWeekView(StudentView):
    """The child's own page."""

    def get(self, request):
        room = request.user.learner.classroom
        return Response(class_week(room) if room else {"periods": [], "lessons": []})


class ClassPdfView(APIView):
    permission_classes = [RolePermission]
    read_roles = ("admin", "teacher", "parent")

    def get(self, request, pk):
        rooms = Classroom.objects.all()
        if request.user.role == "teacher":
            rooms = rooms.filter(class_teacher=request.user)
        elif request.user.role == "parent":
            rooms = rooms.filter(
                learners__guardianships__parent=request.user, learners__status="active").distinct()
        room = get_object_or_404(rooms, pk=pk)
        return send_pdf(timetable_pdf([(f"Timetable: {room}", class_week(room))]), "timetable")


class TeacherPdfView(APIView):
    """A teacher prints their own week. The administrator can print anyone's."""

    permission_classes = [RolePermission]
    read_roles = ("admin", "teacher")

    def get(self, request, pk=None):
        if pk is not None and request.user.role != "admin":
            pk = None
        teacher = request.user if pk is None else get_object_or_404(User, pk=pk, role="teacher")
        title = f"Timetable: {person_name(teacher)}"
        return send_pdf(timetable_pdf([(title, teacher_week(teacher))]), "my-timetable")


class AllPdfView(APIView):
    """Every class that has lessons, one page each."""

    permission_classes = [RolePermission]
    read_roles = ("admin",)

    def get(self, request):
        teachers = Teachers()
        rooms = Classroom.objects.filter(lessons__isnull=False).distinct()
        pages = [(f"Timetable: {room}", class_week(room, teachers)) for room in rooms]
        return send_pdf(timetable_pdf(pages), "timetables")
