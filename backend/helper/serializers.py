from rest_framework import serializers

from .models import HelperSettings, Question


class HelperSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = HelperSettings
        fields = ("is_on", "daily_limit")


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=1000)


class PermissionSerializer(serializers.Serializer):
    allow = serializers.BooleanField()


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = ("id", "question", "answer", "asked_at")


class WorrySerializer(serializers.ModelSerializer):
    learner_name = serializers.CharField(source="learner.full_name")
    classroom_name = serializers.SerializerMethodField()
    followed_up_by = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = (
            "id", "learner_name", "classroom_name", "question", "asked_at",
            "followed_up_at", "followed_up_by",
        )

    def get_classroom_name(self, worry):
        return str(worry.learner.classroom) if worry.learner.classroom else "No class"

    def get_followed_up_by(self, worry):
        person = worry.followed_up_by
        return (person.get_full_name() or person.username) if person else ""


def chats(questions):
    """Groups questions into one chat per child and assignment, newest chat first."""
    groups = {}
    rows = questions.select_related("learner", "assignment__subject", "assignment__classroom")
    for q in rows.order_by("-asked_at", "-id")[:500]:
        groups.setdefault((q.learner_id, q.assignment_id), []).append(q)
    return [
        {
            "id": f"{learner}-{assignment}",
            "learner_name": found[0].learner.full_name,
            "classroom_name": str(found[0].assignment.classroom),
            "subject": found[0].assignment.subject.name,
            "title": found[0].assignment.title,
            "last_at": found[0].asked_at,
            "questions": QuestionSerializer(reversed(found), many=True).data,
        }
        for (learner, assignment), found in groups.items()
    ]
