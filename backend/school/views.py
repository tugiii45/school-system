from base64 import b64encode

from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.http import FileResponse, Http404, HttpResponse
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import RolePermission
from fees.stats import bursar_fees, parent_fees, school_fees
from helper.stats import worries_waiting
from results.stats import class_results, parent_results, school_results
from streaks.stats import parent_badges, parent_streaks, teacher_streaks
from assignments.stats import parent_due, teacher_to_mark
from attendance.stats import parent_summary, school_today, teacher_today

from . import excel
from .enrol import new_parent, usernames
from .logo import clean_logo
from .models import (
    Classroom,
    Guardianship,
    Learner,
    Notice,
    School,
    Subject,
    SubjectTeacher,
    Term,
)
from .serializers import (
    AdmitSerializer,
    ChildSerializer,
    ClassListSerializer,
    ClassroomSerializer,
    ConsentSerializer,
    GuardianshipSerializer,
    LearnerSerializer,
    NoticeSerializer,
    SchoolSerializer,
    SubjectSerializer,
    SubjectTeacherSerializer,
    TermSerializer,
)

EXCEL_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ALL_ROLES = ("admin", "teacher", "bursar", "parent")


class SchoolViewSet(viewsets.ModelViewSet):
    """Shared rules: only administrators write, and new records join the school."""

    permission_classes = [RolePermission]
    read_roles = ("admin",)
    write_roles = ("admin",)

    def perform_create(self, serializer):
        serializer.save(school=School.get())


class SchoolView(RetrieveUpdateAPIView):
    serializer_class = SchoolSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def get_object(self):
        return School.get()


class LogoView(APIView):
    """The school's logo, for the documents."""

    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def get(self, request):
        school = School.get()
        if not school.logo:
            raise Http404
        return FileResponse(school.logo.open("rb"), content_type="image/png")

    def post(self, request):
        picture = clean_logo(request.FILES.get("logo"))
        school = School.get()
        school.logo.delete(save=False)
        school.logo.save("logo.png", picture)
        return Response(SchoolSerializer(school).data)

    def delete(self, request):
        school = School.get()
        school.logo.delete()
        return Response(SchoolSerializer(school).data)


class BrandView(APIView):
    """The school's name and logo. Anyone may see them, because the login page shows them."""

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        school = School.get()
        # The time makes the address new when the logo changes, so nobody keeps the old one.
        logo = ""
        if school.logo:
            try:
                logo = str(int(school.logo.storage.get_modified_time(school.logo.name).timestamp() * 1000))
            except OSError:
                pass  # the file is gone
        return Response({"name": school.name, "logo": logo})


class BrandLogoView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        school = School.get()
        try:
            file = school.logo.open("rb")
        except (OSError, ValueError):  # deleted, or never uploaded
            raise Http404
        response = FileResponse(file, content_type="image/png")
        response["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


class TermViewSet(SchoolViewSet):
    queryset = Term.objects.all()
    serializer_class = TermSerializer
    read_roles = ALL_ROLES

    def perform_destroy(self, term):
        try:
            term.delete()
        except ProtectedError:
            raise ValidationError("This term has exams, so it can't be deleted.")


class SubjectViewSet(SchoolViewSet):
    queryset = Subject.objects.all()
    serializer_class = SubjectSerializer

    def perform_destroy(self, subject):
        try:
            subject.delete()
        except ProtectedError:
            raise ValidationError(
                "This subject has a teacher, homework or lessons, so it can't be deleted.")


class ClassroomViewSet(SchoolViewSet):
    serializer_class = ClassroomSerializer

    def get_queryset(self):
        return (
            Classroom.objects.select_related("class_teacher")
            .prefetch_related("subject_teachers__subject", "subject_teachers__teacher")
            .annotate(learner_count=Count("learners", filter=Q(learners__status="active")))
        )

    def perform_destroy(self, classroom):
        try:
            classroom.delete()
        except ProtectedError:
            raise ValidationError("This class has learners or homework, so it can't be deleted.")

    @action(detail=True, methods=["put"], url_path="subject-teachers")
    def subject_teachers(self, request, pk=None):
        """Saves the whole list of subject teachers for one stream."""
        classroom = self.get_object()
        form = SubjectTeacherSerializer(data=request.data, many=True)
        form.is_valid(raise_exception=True)
        subjects = [row["subject"] for row in form.validated_data]
        if len(subjects) != len(set(subjects)):
            raise ValidationError("Each subject can have one teacher in a class.")
        with transaction.atomic():
            classroom.subject_teachers.exclude(subject__in=subjects).delete()
            for row in form.validated_data:
                SubjectTeacher.objects.update_or_create(
                    classroom=classroom,
                    subject=row["subject"],
                    defaults={"teacher": row["teacher"]},
                )
        return Response(self.get_serializer(self.get_object()).data)


class LearnerViewSet(SchoolViewSet):
    """Administrators see every learner. Teachers see only their own class."""

    read_roles = ("admin", "teacher")
    # No delete: a learner who leaves is marked Transferred or Completed.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        learners = Learner.objects.select_related("classroom").prefetch_related(
            "guardianships__parent"
        )
        if self.request.user.role == "admin":
            return learners
        return learners.filter(classroom__class_teacher=self.request.user, status="active")

    def get_serializer_class(self):
        return LearnerSerializer if self.request.user.role == "admin" else ClassListSerializer


class AdmitView(APIView):
    """Adds a learner and their parent together. If one fails, neither is saved."""

    permission_classes = [RolePermission]
    write_roles = ("admin",)

    @transaction.atomic
    def post(self, request):
        form = AdmitSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        parent, login = form.validated_data["parent"], None
        user = parent.get("id")
        if not user:
            user, password = new_parent(
                parent["first_name"], parent["last_name"], parent["phone"], usernames(),
                parent.get("email", ""),
            )
            user.save()
            login = {
                "name": user.get_full_name(), "username": user.username, "password": password,
            }
        learner = Learner.objects.create(school=School.get(), **form.validated_data["learner"])
        Guardianship.objects.create(
            learner=learner, parent=user, relationship=parent["relationship"]
        )
        # The only time this password can be seen.
        return Response({"id": learner.id, "login": login}, status=201)


class ImportView(APIView):
    """Reads an Excel file of learners. With save=yes it also adds them."""

    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def get(self, request):
        return HttpResponse(excel.template(), content_type=EXCEL_TYPE)

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            raise ValidationError("Choose an Excel file.")
        found = excel.Import(file)
        result = {**found.summary(), "logins": None}
        if request.data.get("save") == "yes":
            if found.problems:
                raise ValidationError("This file still has problems. Nothing was added.")
            if not found.learners:
                raise ValidationError("There is nobody new in this file.")
            logins = found.save()
            # Sent back once, as an Excel file. The passwords can't be read again later.
            result["logins"] = b64encode(excel.login_list(logins)).decode() if logins else ""
        return Response(result)


class GuardianshipViewSet(
    mixins.CreateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    """Administrators link parents to learners, or remove a wrong link."""

    queryset = Guardianship.objects.all()
    serializer_class = GuardianshipSerializer
    permission_classes = [RolePermission]
    write_roles = ("admin",)


class ChildViewSet(viewsets.ReadOnlyModelViewSet):
    """A parent's own children. Every query starts from the logged-in parent."""

    serializer_class = ChildSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("parent",)

    def get_queryset(self):
        return Guardianship.objects.filter(parent=self.request.user).select_related(
            "learner__classroom__class_teacher"
        )

    @action(detail=True, methods=["post"])
    def consent(self, request, pk=None):
        link = self.get_object()
        answer = ConsentSerializer(data=request.data)
        answer.is_valid(raise_exception=True)
        link.consent_at = timezone.now() if answer.validated_data["agree"] else None
        link.save(update_fields=["consent_at"])
        return Response(self.get_serializer(link).data)


class NoticeViewSet(SchoolViewSet):
    serializer_class = NoticeSerializer
    read_roles = ALL_ROLES

    def get_queryset(self):
        role = self.request.user.role
        if role == "admin":
            return Notice.objects.all()
        group = "parents" if role == "parent" else "staff"
        return Notice.objects.filter(audience__in=["everyone", group])


class SummaryView(APIView):
    """The real numbers on the dashboard. Each role gets only its own."""

    permission_classes = [RolePermission]
    read_roles = ALL_ROLES

    def get(self, request):
        term = Term.current()
        data = {"term": str(term) if term else ""}
        active = Learner.objects.filter(status="active")
        if request.user.role == "admin":
            newest = Learner.objects.select_related("classroom").order_by("-admitted_on", "-id")[:5]
            data |= {
                "learners": active.count(),
                "staff": User.objects.filter(is_active=True).exclude(role="parent").count(),
                "classes": Classroom.objects.count(),
                "attendance": school_today(),
                **school_results(),
                **school_fees(),
                "worries": worries_waiting(request.user),
                "admissions": [
                    {
                        "id": learner.id,
                        "name": learner.full_name,
                        "classroom": str(learner.classroom) if learner.classroom else "No class",
                        "status": learner.get_status_display(),
                        "admission_number": learner.admission_number,
                        "admitted_on": learner.admitted_on,
                    }
                    for learner in newest
                ],
            }
        elif request.user.role == "teacher":
            data["learners"] = active.filter(classroom__class_teacher=request.user).count()
            data["attendance"] = teacher_today(request.user)
            data |= teacher_to_mark(request.user)
            data |= class_results(request.user)
            data["streak"] = teacher_streaks(request.user)
            data["worries"] = worries_waiting(request.user)
        elif request.user.role == "parent":
            data |= parent_summary(request.user)
            data |= parent_results(request.user)
            data |= parent_fees(request.user)
            data["due"] = parent_due(request.user)
            data["streak"] = parent_streaks(request.user)
            data["badges"] = parent_badges(request.user)
        elif request.user.role == "bursar":
            data |= bursar_fees()
        return Response(data)
