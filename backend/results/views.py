from django.db import transaction
from django.db.models import Count
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from assignments.models import teaching_options
from school.models import Classroom, Guardianship, Learner, School, Subject, Term
from school.serializers import person_name

from .calc import results_for
from .models import Exam, Level, Mark, MarkSheet, ReportComment
from .report import build_reports
from .serializers import (
    ClassTermSerializer,
    CommentSerializer,
    ExamSerializer,
    LevelSerializer,
    SheetQuerySerializer,
    SheetSaveSerializer,
    check_levels,
    comments_for,
)

STAFF = ("admin", "teacher")


def read(serializer_class, request, data):
    form = serializer_class(data=data, context={"request": request})
    form.is_valid(raise_exception=True)
    return form.validated_data


class LevelsView(APIView):
    permission_classes = [RolePermission]
    read_roles = STAFF
    write_roles = ("admin",)

    def get(self, request):
        return Response(LevelSerializer(Level.objects.all(), many=True).data)

    def put(self, request):
        form = LevelSerializer(data=request.data, many=True)
        form.is_valid(raise_exception=True)
        with transaction.atomic():
            for row in check_levels(form.validated_data):
                Level.objects.update_or_create(
                    school=School.get(), position=row["position"], defaults=row
                )
        return self.get(request)


class ExamViewSet(viewsets.ModelViewSet):
    queryset = Exam.objects.select_related("term")
    serializer_class = ExamSerializer
    permission_classes = [RolePermission]
    read_roles = STAFF
    write_roles = ("admin",)

    def perform_destroy(self, exam):
        if exam.sheets.exists():
            raise ValidationError("This exam has marks, so it can't be deleted.")
        exam.delete()


class ChoicesView(APIView):
    """The classes and subjects this person can enter marks for."""

    permission_classes = [RolePermission]
    read_roles = STAFF

    def get(self, request):
        if request.user.role == "admin":
            subjects = list(Subject.objects.all())
            options = [(c, subjects) for c in Classroom.objects.all()]
        else:
            options = teaching_options(request.user)
        return Response([
            {
                "id": classroom.id,
                "name": str(classroom),
                "is_mine": classroom.class_teacher_id == request.user.id,
                "subjects": [{"id": s.id, "name": s.name} for s in subjects],
            }
            for classroom, subjects in options
        ])


class SheetView(APIView):
    """Open or save the marks of one class in one subject."""

    permission_classes = [RolePermission]
    read_roles = write_roles = STAFF

    def get(self, request):
        return self.show(**read(SheetQuerySerializer, request, request.query_params))

    def post(self, request):
        data = read(SheetSaveSerializer, request, request.data)
        key = {k: data[k] for k in ("exam", "classroom", "subject")}
        with transaction.atomic():
            sheet, _ = MarkSheet.objects.update_or_create(
                **key, defaults={"out_of": data["out_of"], "saved_by": request.user}
            )
            for m in data["marks"]:
                if m["absent"] or m["score"] is not None:
                    Mark.objects.update_or_create(
                        sheet=sheet, learner_id=m["learner"],
                        defaults={"score": None if m["absent"] else m["score"]},
                    )
                else:  # left empty: not marked yet
                    Mark.objects.filter(sheet=sheet, learner=m["learner"]).delete()
        return self.show(**key)

    def show(self, exam, classroom, subject):
        sheet = MarkSheet.objects.filter(exam=exam, classroom=classroom, subject=subject).first()
        marks = {m.learner_id: m for m in sheet.marks.all()} if sheet else {}
        return Response({
            "can_edit": not exam.is_published,
            "out_of": sheet.out_of if sheet else 100,
            "saved_by": person_name(sheet.saved_by) if sheet else "",
            "saved_at": sheet.updated_at if sheet else None,
            "learners": [
                {
                    "id": x.id,
                    "name": x.full_name,
                    "admission_number": x.admission_number,
                    "score": float(marks[x.id].score)
                    if x.id in marks and marks[x.id].score is not None
                    else None,
                    "absent": x.id in marks and marks[x.id].score is None,
                }
                for x in classroom.learners.filter(status="active")
            ],
        })


class ProgressView(APIView):
    """Which marks are in, so the administrator knows when an exam is ready to publish."""

    permission_classes = [RolePermission]
    read_roles = ("admin",)

    def get(self, request, pk):
        exam = get_object_or_404(Exam, pk=pk)
        sheets = exam.sheets.select_related("subject").annotate(entered=Count("marks"))
        by_class = {}
        for s in sheets.order_by("subject__name"):
            by_class.setdefault(s.classroom_id, []).append(
                {"name": s.subject.name, "entered": s.entered}
            )
        return Response([
            {
                "id": c.id,
                "name": str(c),
                "learners": c.learners.filter(status="active").count(),
                "subjects": by_class.get(c.id, []),
            }
            for c in Classroom.objects.all()
        ])


class ClassResultsView(APIView):
    """Everyone in a class for one term. For the class teacher and the administrator."""

    permission_classes = [RolePermission]
    read_roles = STAFF

    def get(self, request):
        data = read(ClassTermSerializer, request, request.query_params)
        learners = list(data["classroom"].learners.filter(status="active"))
        exams, results = results_for(learners, data["term"], published_only=False)
        comments = comments_for(learners, data["term"])
        return Response({
            "exams": ExamSerializer(exams, many=True).data,
            "learners": [
                {"id": x.id, "name": x.full_name, **results[x.id], **comments[x.id]}
                for x in learners
            ],
        })


class CommentView(APIView):
    """The class teacher writes one comment and the administrator the head's comment."""

    permission_classes = [RolePermission]
    write_roles = STAFF

    def post(self, request):
        data = read(CommentSerializer, request, request.data)
        field = "head_comment" if request.user.role == "admin" else "teacher_comment"
        ReportComment.objects.update_or_create(
            learner=data["learner"], term=data["term"], defaults={field: data["comment"]}
        )
        return Response({field: data["comment"]})


class ChildrenView(APIView):
    """A parent's own children, with every term that has published results."""

    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request):
        answer = []
        for link in Guardianship.objects.filter(parent=request.user).select_related("learner"):
            child = link.learner
            terms = Term.objects.filter(
                exams__is_published=True, exams__sheets__marks__learner=child
            ).distinct()
            reports = []
            for term in terms:
                exams, results = results_for([child], term, published_only=True)
                reports.append({
                    "term": term.id,
                    "term_name": str(term),
                    "exams": ExamSerializer(exams, many=True).data,
                    **results[child.id],
                    **comments_for([child], term)[child.id],
                })
            answer.append({"id": child.id, "name": child.full_name, "reports": reports})
        return Response(answer)


def send_pdf(pdf, name):
    if pdf is None:
        raise Http404
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{name}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


class ReportView(APIView):
    """One learner's report card."""

    permission_classes = [RolePermission]
    read_roles = ("admin", "teacher", "parent")

    def get(self, request, learner_id, term_id):
        learners = Learner.objects.select_related("classroom")
        if request.user.role == "teacher":
            learners = learners.filter(classroom__class_teacher=request.user)
        elif request.user.role == "parent":
            learners = learners.filter(guardianships__parent=request.user)
        learner = get_object_or_404(learners, pk=learner_id)
        term = get_object_or_404(Term, pk=term_id)
        published_only = request.user.role == "parent"
        return send_pdf(build_reports([learner], term, published_only), "report-card")


class ClassReportsView(APIView):
    """All report cards of a class in one PDF, ready to print."""

    permission_classes = [RolePermission]
    read_roles = STAFF

    def get(self, request):
        data = read(ClassTermSerializer, request, request.query_params)
        learners = data["classroom"].learners.filter(status="active").select_related("classroom")
        return send_pdf(build_reports(learners, data["term"], published_only=False), "report-cards")
