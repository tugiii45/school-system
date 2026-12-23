"""What a child can do. Every query starts from request.user.learner."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from streaks.rules import save_best
from students.views import StudentView

from .files import delete_after_save, pdf_response
from .models import Assignment, Submission
from .serializers import SubmissionSerializer, WorkSerializer, work_for


class MyAssignmentsView(StudentView):
    def get(self, request):
        return Response(work_for(request.user.learner))


class SubmitView(StudentView):
    parser_classes = [MultiPartParser]  # the format browsers use to send files

    @transaction.atomic
    def post(self, request, pk):
        learner = request.user.learner
        assignment = get_object_or_404(Assignment.for_learner(learner), pk=pk)
        submission = Submission.objects.filter(assignment=assignment, learner=learner).first()
        if submission and not submission.can_replace:
            raise ValidationError(
                "Your teacher has already marked this."
                if submission.marked_at
                else "The due date has passed, so you can't change what you handed in."
            )

        form = WorkSerializer(data=request.data, context={"submission": submission})
        form.is_valid(raise_exception=True)
        data = form.validated_data

        submission = submission or Submission(assignment=assignment, learner=learner)
        old_file = submission.pdf.name
        submission.text = data["text"]
        if data.get("pdf"):
            submission.pdf = data["pdf"]
        elif data["remove_pdf"]:
            submission.pdf = ""
        submission.submitted_at = timezone.now()
        submission.save()

        if old_file and old_file != submission.pdf.name:
            delete_after_save(submission.pdf.storage, old_file)
        save_best(learner)
        return Response(SubmissionSerializer(submission).data)


class MyPdfView(StudentView):
    def get(self, request, pk):
        return pdf_response(get_object_or_404(request.user.learner.submissions, pk=pk))


class QuestionPdfView(StudentView):
    """The teacher's PDF for one of the child's own assignments."""

    def get(self, request, pk):
        mine = Assignment.visible_to(request.user.learner)
        return pdf_response(get_object_or_404(mine.distinct(), pk=pk))
