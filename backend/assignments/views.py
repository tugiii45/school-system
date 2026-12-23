from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from school.models import Guardianship, Learner

from streaks.models import Excuse
from streaks.rules import excused_learners, save_best, streak_for

from .files import delete_after_save, pdf_response
from .models import Assignment, Submission, teaching_options
from .serializers import (
    AssignmentSerializer,
    ExcuseSerializer,
    MarkSerializer,
    SubmissionSerializer,
    work_for,
)


class AssignmentViewSet(viewsets.ModelViewSet):
    """The assignments a teacher may set and mark. See Assignment.managed_by."""

    serializer_class = AssignmentSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("teacher",)

    def get_queryset(self):
        return (
            Assignment.managed_by(self.request.user)
            .select_related("classroom", "subject")
            .annotate(
                learner_count=Count(
                    "classroom__learners",
                    filter=Q(classroom__learners__status="active"),
                    distinct=True,
                ),
                submitted_count=Count("submissions", distinct=True),
                to_mark_count=Count(
                    "submissions", filter=Q(submissions__marked_at__isnull=True), distinct=True
                ),
            )
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_destroy(self, assignment):
        if assignment.submissions.exists():
            raise ValidationError("Learners have handed in work, so this can't be deleted.")
        if assignment.pdf:
            delete_after_save(assignment.pdf.storage, assignment.pdf.name)
        assignment.delete()

    @action(detail=False, methods=["get"])
    def choices(self, request):
        """The classes and subjects this teacher can choose in the form."""
        return Response([
            {
                "id": classroom.id,
                "name": str(classroom),
                "subjects": [{"id": s.id, "name": s.name} for s in subjects],
            }
            for classroom, subjects in teaching_options(request.user)
        ])

    @action(detail=True, methods=["get"])
    def submissions(self, request, pk=None):
        """Everyone in the class, with their work or nothing yet."""
        assignment = self.get_object()
        work = {s.learner_id: s for s in assignment.submissions.select_related("assignment")}
        learners = Learner.objects.filter(
            Q(classroom=assignment.classroom, status="active") | Q(id__in=work)
        )
        learners = [
            x for x in learners if x.id in work or x.in_class_since <= assignment.due_date
        ]
        excused = excused_learners(assignment, learners)
        by_teacher = set(assignment.excuses.values_list("learner", flat=True))
        return Response([
            {
                "learner": learner.id,
                "name": learner.full_name,
                "submission": (
                    SubmissionSerializer(work[learner.id]).data if learner.id in work else None
                ),
                "is_excused": learner.id in excused,
                "excused_by_teacher": learner.id in by_teacher,
            }
            for learner in learners
        ])

    @action(detail=True, methods=["post"])
    def excuse(self, request, pk=None):
        """Excuse a learner, for example for illness, so it doesn't break their streak."""
        assignment = self.get_object()
        form = ExcuseSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        learner = get_object_or_404(
            Learner, pk=form.validated_data["learner"], classroom=assignment.classroom
        )
        if form.validated_data["excused"]:
            Excuse.objects.get_or_create(
                assignment=assignment, learner=learner, defaults={"given_by": request.user}
            )
            save_best(learner)
        else:
            Excuse.objects.filter(assignment=assignment, learner=learner).delete()
        return Response({"excused": form.validated_data["excused"]})


class MarkView(APIView):
    permission_classes = [RolePermission]
    write_roles = ("teacher",)

    def post(self, request, pk):
        submission = get_object_or_404(
            Submission.objects.select_related("assignment"),
            pk=pk,
            assignment__in=Assignment.managed_by(request.user),
        )
        form = MarkSerializer(data=request.data, context={"submission": submission})
        form.is_valid(raise_exception=True)
        submission.score = form.validated_data["score"]
        submission.feedback = form.validated_data["feedback"]
        submission.marked_by = request.user
        submission.marked_at = timezone.now()
        submission.save(update_fields=["score", "feedback", "marked_by", "marked_at"])
        return Response(SubmissionSerializer(submission).data)


class QuestionPdfView(APIView):
    """The teacher's PDF, for its teachers or a parent of a child who has the work."""

    permission_classes = [RolePermission]
    read_roles = ("teacher", "parent")

    def get(self, request, pk):
        assignment = get_object_or_404(Assignment, pk=pk)
        if request.user.role == "teacher":
            allowed = Assignment.managed_by(request.user).filter(pk=pk).exists()
        else:
            allowed = any(
                Assignment.visible_to(child).filter(pk=pk).exists()
                for child in Learner.objects.filter(guardianships__parent=request.user)
            )
        if not allowed:
            raise Http404
        return pdf_response(assignment)


class PdfView(APIView):
    """The PDF, for the teachers of that work or the child's own parent."""

    permission_classes = [RolePermission]
    read_roles = ("teacher", "parent")

    def get(self, request, pk):
        if request.user.role == "teacher":
            allowed = Submission.objects.filter(assignment__in=Assignment.managed_by(request.user))
        else:
            allowed = Submission.objects.filter(learner__guardianships__parent=request.user)
        return pdf_response(get_object_or_404(allowed, pk=pk))


class ChildrenView(APIView):
    """A parent's view of each child's homework."""

    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request):
        links = Guardianship.objects.filter(parent=request.user).select_related(
            "learner__classroom", "learner__pin"
        )
        return Response([
            {
                "id": link.id,
                "name": link.learner.full_name,
                "first_name": link.learner.first_name,
                "is_active": link.learner.status == "active",
                "has_pin": hasattr(link.learner, "pin"),
                "has_consent": link.consent_at is not None,
                "assignments": work_for(link.learner),
                "streak": streak_for(link.learner),
            }
            for link in links
        ])
