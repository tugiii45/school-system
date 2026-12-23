from rest_framework import serializers

from assignments.models import teaching_options
from school.models import Classroom, Learner, Subject, Term

from .models import Exam, Level, MarkSheet, ReportComment


class LevelSerializer(serializers.ModelSerializer):
    class Meta:
        model = Level
        fields = ("position", "code", "name", "min_percent")


def check_levels(rows):
    """All 4 are saved together, so the ranges can never overlap or leave a gap."""
    rows = sorted(rows, key=lambda r: r["position"])
    if [r["position"] for r in rows] != [1, 2, 3, 4]:
        raise serializers.ValidationError("Send all 4 levels.")
    starts = [r["min_percent"] for r in rows]
    if any(high <= low for high, low in zip(starts, starts[1:])):
        raise serializers.ValidationError("Each level must start higher than the one below it.")
    if starts[-1] != 0:
        raise serializers.ValidationError("The lowest level must start at 0.")
    return rows


class ExamSerializer(serializers.ModelSerializer):
    term_name = serializers.CharField(source="term.__str__", read_only=True)

    class Meta:
        model = Exam
        fields = ("id", "name", "term", "term_name", "is_published")

    def validate(self, data):
        old = self.instance
        term = data.get("term") or old.term
        name = data.get("name") or old.name
        same = Exam.objects.filter(term=term, name__iexact=name)
        if old:
            same = same.exclude(pk=old.pk)
            if term != old.term and old.sheets.exists():
                raise serializers.ValidationError("This exam has marks, so its term can't change.")
        if same.exists():
            raise serializers.ValidationError("That term already has an exam with this name.")
        if data.get("is_published") and not (old and old.sheets.filter(marks__isnull=False).exists()):
            raise serializers.ValidationError("There are no marks to publish yet.")
        return data


class SheetQuerySerializer(serializers.Serializer):
    """Which sheet, and whether this person may use it."""

    exam = serializers.PrimaryKeyRelatedField(queryset=Exam.objects.select_related("term"))
    classroom = serializers.PrimaryKeyRelatedField(queryset=Classroom.objects.all())
    subject = serializers.PrimaryKeyRelatedField(queryset=Subject.objects.all())

    def validate(self, data):
        user = self.context["request"].user
        if user.role != "admin":
            allowed = dict(teaching_options(user))
            if data["subject"] not in allowed.get(data["classroom"], []):
                raise serializers.ValidationError("You don't teach this subject in this class.")
        return data


class MarkSerializer(serializers.Serializer):
    learner = serializers.IntegerField()
    score = serializers.DecimalField(
        max_digits=5, decimal_places=1, min_value=0, allow_null=True, default=None
    )
    absent = serializers.BooleanField(default=False)


class SheetSaveSerializer(SheetQuerySerializer):
    out_of = serializers.IntegerField(min_value=1, max_value=1000)
    marks = MarkSerializer(many=True)

    def validate(self, data):
        data = super().validate(data)
        if data["exam"].is_published:
            raise serializers.ValidationError(
                "This exam is published. The administrator must unpublish it before marks change."
            )
        learners = {x.id: x for x in data["classroom"].learners.filter(status="active")}
        ids = [m["learner"] for m in data["marks"]]
        if len(ids) != len(set(ids)) or not set(ids) <= set(learners):
            raise serializers.ValidationError("The class list has changed. Reload the page.")
        for m in data["marks"]:
            if m["score"] is not None and m["score"] > data["out_of"]:
                name = learners[m["learner"]].full_name
                raise serializers.ValidationError(
                    f"{name} has {m['score']}, which is more than {data['out_of']}."
                )
        # Marks of learners who have since left stay, so they must still fit.
        kept = MarkSheet.objects.filter(
            exam=data["exam"], classroom=data["classroom"], subject=data["subject"],
            marks__score__gt=data["out_of"],
        ).exclude(marks__learner__in=ids)
        if kept.exists():
            raise serializers.ValidationError("A learner who left has more marks than this total.")
        return data


class ClassTermSerializer(serializers.Serializer):
    """A class for report cards: the administrator's choice, or the teacher's own class."""

    classroom = serializers.PrimaryKeyRelatedField(queryset=Classroom.objects.all())
    term = serializers.PrimaryKeyRelatedField(queryset=Term.objects.all())

    def validate_classroom(self, classroom):
        user = self.context["request"].user
        if user.role != "admin" and classroom.class_teacher_id != user.id:
            raise serializers.ValidationError("You are not the class teacher of this class.")
        return classroom


class CommentSerializer(serializers.Serializer):
    learner = serializers.PrimaryKeyRelatedField(queryset=Learner.objects.all())
    term = serializers.PrimaryKeyRelatedField(queryset=Term.objects.all())
    comment = serializers.CharField(max_length=300, allow_blank=True)

    def validate_learner(self, learner):
        user = self.context["request"].user
        if user.role != "admin" and (
            not learner.classroom or learner.classroom.class_teacher_id != user.id
        ):
            raise serializers.ValidationError("This learner is not in your class.")
        return learner


def comments_for(learners, term):
    found = {c.learner_id: c for c in ReportComment.objects.filter(learner__in=learners, term=term)}
    return {
        x.id: {
            "teacher_comment": found[x.id].teacher_comment if x.id in found else "",
            "head_comment": found[x.id].head_comment if x.id in found else "",
        }
        for x in learners
    }
