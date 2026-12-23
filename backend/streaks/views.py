from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import RolePermission
from school.models import Learner
from students.views import StudentView

from .rules import streak_for, streaks_for


class MyStreakView(StudentView):
    """The child's own streak."""

    def get(self, request):
        return Response(streak_for(request.user.learner))


class ClassStreaksView(APIView):
    """The streaks in a class teacher's own class. Children never see each other's."""

    permission_classes = [RolePermission]
    read_roles = ("teacher",)

    def get(self, request):
        learners = Learner.objects.filter(classroom__class_teacher=request.user, status="active")
        return Response([
            {"learner": learner, "current": s["current"], "best": s["best"]}
            for learner, s in streaks_for(learners).items()
        ])
