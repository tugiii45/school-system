import logging
from datetime import timedelta

from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from assignments.models import Assignment
from school.models import Guardianship
from students.views import StudentView

from . import ai
from .models import HelperPermission, HelperSettings, Question
from .safety import SAFE_REPLY, hide_details, is_worrying
from .serializers import (
    AskSerializer,
    HelperSettingsSerializer,
    PermissionSerializer,
    QuestionSerializer,
    WorrySerializer,
    chats,
)

log = logging.getLogger(__name__)


class HelperResting(APIException):
    status_code = 500
    default_detail = "The helper can't answer right now. Try again later, or ask your teacher."


class MyHelperView(StudentView):
    """The chat a child opens from one assignment."""

    def get(self, request, pk):
        return Response(self.state(request, self.find(request, pk)))

    def post(self, request, pk):
        learner = request.user.learner
        assignment = self.find(request, pk)
        form = AskSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        text = form.validated_data["question"]

        blocked = self.why_not(request, assignment)
        # Checked before the limits: a child in trouble must always get through.
        if is_worrying(text):
            return self.worry(request, assignment, text)
        if blocked:
            raise ValidationError(blocked)
        if self.left(learner) < 1:
            raise ValidationError("You have used all your questions for today. Try again tomorrow.")
        recent = timezone.now() - timedelta(minutes=5)
        if learner.helper_questions.filter(
            answer="", is_worrying=False, asked_at__gte=recent
        ).exists():
            raise ValidationError("Wait for the answer to your last question first.")

        # Saved before asking, so that two quick clicks can't get past the limit.
        question = Question.objects.create(assignment=assignment, learner=learner, question=text)
        try:
            answer = ai.ask(ai.rules_for(assignment), self.messages(assignment, learner, text))
        except ai.HelperProblem as problem:
            question.delete()  # a question without an answer doesn't count
            log.warning("AI helper: %s", problem)
            raise HelperResting()
        except Exception:
            question.delete()
            raise
        if ai.ALARM in answer:
            question.delete()
            return self.worry(request, assignment, text)
        question.answer = answer
        question.save(update_fields=["answer"])
        return Response(self.state(request, assignment))

    def find(self, request, pk):
        mine = Assignment.for_learner(request.user.learner)
        return get_object_or_404(mine.select_related("classroom", "subject"), pk=pk)

    def why_not(self, request, assignment):
        if not HelperSettings.get().is_on:
            return "The homework helper is switched off at your school."
        if not HelperPermission.objects.filter(link=request.user.link).exists():
            return "Ask your parent to allow the homework helper first."
        if not assignment.ai_helper:
            return "Your teacher wants you to do this one without the helper."
        return ""

    def left(self, learner):
        today = learner.helper_questions.filter(
            asked_at__date=timezone.localdate(), is_worrying=False
        )
        return max(0, HelperSettings.get().daily_limit - today.count())

    def messages(self, assignment, learner, text):
        """The last few questions, so the helper remembers what it was talking about."""
        earlier = Question.ordinary().filter(assignment=assignment, learner=learner)
        messages = []
        for q in reversed(earlier.order_by("-asked_at", "-id")[:6]):
            messages.append({"role": "user", "content": hide_details(q.question, learner)})
            messages.append({"role": "assistant", "content": q.answer})
        messages.append({"role": "user", "content": hide_details(text, learner)})
        return messages

    def worry(self, request, assignment, text):
        Question.objects.create(
            assignment=assignment, learner=request.user.learner, question=text,
            answer=SAFE_REPLY, is_worrying=True,
        )
        return Response({**self.state(request, assignment), "safe_reply": SAFE_REPLY})

    def state(self, request, assignment):
        learner = request.user.learner
        questions = Question.ordinary().filter(assignment=assignment, learner=learner)
        return {
            "blocked": self.why_not(request, assignment),
            "left": self.left(learner),
            "practice": settings.HELPER_AI == "practice",
            "questions": QuestionSerializer(questions, many=True).data,
            "safe_reply": "",
        }


class ChatsView(APIView):
    """The chats about homework that a teacher sets or marks."""

    permission_classes = [RolePermission]
    read_roles = ("teacher",)

    def get(self, request):
        managed = Assignment.managed_by(request.user)
        return Response(chats(Question.ordinary().filter(assignment__in=managed)))


class ChildrenView(APIView):
    """A parent's children: whether each may use the helper, and what they asked."""

    permission_classes = [RolePermission]
    read_roles = ("parent",)

    def get(self, request):
        links = Guardianship.objects.filter(parent=request.user).select_related(
            "learner", "helper_permission"
        )
        return Response([
            {
                "id": link.id,
                "name": link.learner.full_name,
                "first_name": link.learner.first_name,
                "is_active": link.learner.status == "active",
                "has_consent": link.consent_at is not None,
                "allowed": hasattr(link, "helper_permission"),
                "chats": chats(Question.ordinary().filter(learner=link.learner)),
            }
            for link in links
        ])


class PermissionView(APIView):
    permission_classes = [RolePermission]
    write_roles = ("parent",)

    def post(self, request, link_id):
        link = get_object_or_404(Guardianship, pk=link_id, parent=request.user)
        form = PermissionSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        if form.validated_data["allow"]:
            HelperPermission.objects.get_or_create(link=link)
        else:
            HelperPermission.objects.filter(link=link).delete()
        return Response({"allowed": form.validated_data["allow"]})


class WorriesView(APIView):
    """Messages an adult at school should follow up. See Question.worries_for."""

    permission_classes = [RolePermission]
    read_roles = ("admin", "teacher")

    def get(self, request):
        worries = Question.worries_for(request.user).select_related(
            "learner__classroom", "followed_up_by"
        )
        return Response(WorrySerializer(worries.order_by("-asked_at")[:200], many=True).data)


class FollowUpView(APIView):
    permission_classes = [RolePermission]
    write_roles = ("admin", "teacher")

    def post(self, request, pk):
        worry = get_object_or_404(Question.worries_for(request.user), pk=pk)
        if not worry.followed_up_at:
            worry.followed_up_at = timezone.now()
            worry.followed_up_by = request.user
            worry.save(update_fields=["followed_up_at", "followed_up_by"])
        return Response(WorrySerializer(worry).data)


class HelperSettingsView(RetrieveUpdateAPIView):
    serializer_class = HelperSettingsSerializer
    permission_classes = [RolePermission]
    read_roles = write_roles = ("admin",)

    def get_object(self):
        return HelperSettings.get()

    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        response.data["service"] = settings.HELPER_AI
        return response
