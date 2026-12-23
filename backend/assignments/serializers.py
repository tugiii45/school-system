from django.utils import timezone
from rest_framework import serializers

from streaks.rules import excused_assignments

from .files import check_pdf, delete_after_save
from .models import Assignment, Submission, teaching_options


class AssignmentSerializer(serializers.ModelSerializer):
    """For the teacher who sets the work."""

    classroom_name = serializers.CharField(source="classroom.__str__", read_only=True)
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    learner_count = serializers.IntegerField(read_only=True, default=0)
    submitted_count = serializers.IntegerField(read_only=True, default=0)
    to_mark_count = serializers.IntegerField(read_only=True, default=0)
    # write_only: the file's location is never sent. The PDF views deliver the file.
    pdf = serializers.FileField(write_only=True, required=False, validators=[check_pdf])
    remove_pdf = serializers.BooleanField(write_only=True, default=False)
    has_pdf = serializers.SerializerMethodField()

    class Meta:
        model = Assignment
        fields = (
            "id", "classroom", "classroom_name", "subject", "subject_name", "title", "instructions",
            "due_date", "max_marks", "learner_count", "submitted_count", "to_mark_count",
            "pdf", "remove_pdf", "has_pdf", "ai_helper",
        )

    def get_has_pdf(self, assignment):
        return bool(assignment.pdf)

    def validate(self, data):
        old = self.instance
        classroom = data.get("classroom") or old.classroom
        subject = data.get("subject") or old.subject
        allowed = dict(teaching_options(self.context["request"].user))
        if subject not in allowed.get(classroom, []):
            raise serializers.ValidationError("You don't teach this subject in this class.")
        keeps_pdf = bool(old and old.pdf) and not data.get("remove_pdf")
        text = data.get("instructions", old.instructions if old else "")
        if not text and not data.get("pdf") and not keeps_pdf:
            raise serializers.ValidationError("Type the instructions or attach a PDF.")
        return data

    def create(self, data):
        data.pop("remove_pdf", None)
        return super().create(data)

    def update(self, assignment, data):
        old_file = assignment.pdf.name
        if data.pop("remove_pdf", False) and not data.get("pdf"):
            data["pdf"] = ""
        assignment = super().update(assignment, data)
        if old_file and old_file != assignment.pdf.name:
            delete_after_save(Assignment._meta.get_field("pdf").storage, old_file)
        return assignment

    def validate_classroom(self, classroom):
        if self.instance and classroom != self.instance.classroom:
            raise serializers.ValidationError("You can't move an assignment to another class.")
        return classroom

    def validate_due_date(self, date):
        unchanged = self.instance and date == self.instance.due_date
        if date < timezone.localdate() and not unchanged:
            raise serializers.ValidationError("Choose today or a later day.")
        return date

    def validate_max_marks(self, value):
        if self.instance:
            top = self.instance.submissions.filter(score__isnull=False).order_by("-score").first()
            if top and (value is None or value < top.score):
                raise serializers.ValidationError(
                    f"A learner already has {top.score} marks, so this can't be lower."
                )
        return value


class SubmissionSerializer(serializers.ModelSerializer):
    has_pdf = serializers.SerializerMethodField()
    is_late = serializers.BooleanField(read_only=True)
    can_replace = serializers.BooleanField(read_only=True)

    class Meta:
        model = Submission
        # The file's location is never sent. The PDF views deliver the file itself.
        fields = (
            "id", "text", "has_pdf", "submitted_at", "is_late", "can_replace",
            "score", "feedback", "marked_at",
        )

    def get_has_pdf(self, submission):
        return bool(submission.pdf)


class MarkSerializer(serializers.Serializer):
    """The teacher's marks. Needs the submission passed in as context."""

    score = serializers.IntegerField(min_value=0, allow_null=True, default=None)
    feedback = serializers.CharField(max_length=5000, allow_blank=True, default="")

    def validate(self, data):
        max_marks = self.context["submission"].assignment.max_marks
        if max_marks is None:
            data["score"] = None
            if not data["feedback"]:
                raise serializers.ValidationError({"feedback": "Write a comment."})
        elif data["score"] is None:
            raise serializers.ValidationError({"score": "Enter the marks."})
        elif data["score"] > max_marks:
            raise serializers.ValidationError({"score": f"The most is {max_marks}."})
        return data


class ExcuseSerializer(serializers.Serializer):
    learner = serializers.IntegerField()
    excused = serializers.BooleanField()


class WorkSerializer(serializers.Serializer):
    """What a child hands in. Needs their existing submission (or None) as context."""

    text = serializers.CharField(max_length=20000, allow_blank=True, default="")
    pdf = serializers.FileField(required=False, validators=[check_pdf])
    remove_pdf = serializers.BooleanField(default=False)

    def validate(self, data):
        old = self.context["submission"]
        keeps_pdf = bool(old and old.pdf) and not data["remove_pdf"]
        if not data["text"] and not data.get("pdf") and not keeps_pdf:
            raise serializers.ValidationError("Type an answer or add your scanned pages first.")
        return data


def work_for(learner):
    """A learner's assignments, each with their own submission. For child and parent."""
    submissions = {
        s.assignment_id: s for s in learner.submissions.select_related("assignment")
    }
    excused = excused_assignments(learner)
    return [
        {
            "id": a.id,
            "is_excused": a.id in excused,
            "subject": a.subject.name,
            "title": a.title,
            "instructions": a.instructions,
            "has_pdf": bool(a.pdf),
            "due_date": a.due_date,
            "is_past_due": a.is_past_due,
            "max_marks": a.max_marks,
            "submission": (
                SubmissionSerializer(submissions[a.id]).data if a.id in submissions else None
            ),
        }
        for a in Assignment.visible_to(learner).select_related("subject").distinct()
    ]
