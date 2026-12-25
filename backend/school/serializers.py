from rest_framework import serializers

from accounts.models import User

from .enrol import clean_phone, parents_by_phone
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


def person_name(user):
    return (user.get_full_name() or user.username) if user else ""


def check_not_taken(serializer, message, **lookup):
    """Give a friendly message instead of a database error for duplicates."""
    matches = serializer.Meta.model.objects.filter(school=School.get(), **lookup)
    if serializer.instance:
        matches = matches.exclude(pk=serializer.instance.pk)
    if matches.exists():
        raise serializers.ValidationError(message)


class SchoolSerializer(serializers.ModelSerializer):
    has_logo = serializers.SerializerMethodField()

    class Meta:
        model = School
        fields = ("name", "phone", "email", "address", "motto", "payment_details", "has_logo")

    def get_has_logo(self, school):
        return bool(school.logo)


class TermSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="__str__", read_only=True)
    is_current = serializers.BooleanField(read_only=True)

    class Meta:
        model = Term
        fields = ("id", "name", "year", "number", "start_date", "end_date", "is_current")

    def validate(self, data):
        def value(field):
            return data.get(field, getattr(self.instance, field, None))

        start, end = value("start_date"), value("end_date")
        if end <= start:
            raise serializers.ValidationError({"end_date": "This must be after the start date."})
        check_not_taken(
            self, "That term already exists.", year=value("year"), number=value("number")
        )
        check_not_taken(
            self, "These dates overlap another term.", start_date__lte=end, end_date__gte=start
        )
        return data


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ("id", "name")

    def validate_name(self, name):
        check_not_taken(self, "That subject is already on the list.", name__iexact=name)
        return name


class SubjectTeacherSerializer(serializers.ModelSerializer):
    teacher = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="teacher", is_active=True)
    )
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    teacher_name = serializers.SerializerMethodField()

    class Meta:
        model = SubjectTeacher
        fields = ("subject", "subject_name", "teacher", "teacher_name")

    def get_teacher_name(self, link):
        return person_name(link.teacher)


class ClassroomSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="__str__", read_only=True)
    class_teacher = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="teacher", is_active=True),
        allow_null=True,
        required=False,
    )
    class_teacher_name = serializers.SerializerMethodField()
    learner_count = serializers.IntegerField(read_only=True, default=0)
    subject_teachers = SubjectTeacherSerializer(many=True, read_only=True)

    class Meta:
        model = Classroom
        fields = (
            "id", "name", "grade", "stream", "class_teacher", "class_teacher_name", "learner_count",
            "subject_teachers",
        )

    def get_class_teacher_name(self, classroom):
        return person_name(classroom.class_teacher)

    def validate(self, data):
        check_not_taken(
            self,
            "That class already exists.",
            grade=data.get("grade", getattr(self.instance, "grade", None)),
            stream__iexact=data.get("stream", getattr(self.instance, "stream", "")),
        )
        return data


class GuardianshipSerializer(serializers.ModelSerializer):
    parent = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="parent", is_active=True)
    )
    parent_name = serializers.SerializerMethodField()
    phone = serializers.CharField(source="parent.phone", read_only=True)

    class Meta:
        model = Guardianship
        fields = ("id", "learner", "parent", "parent_name", "phone", "relationship", "consent_at")
        # Only the parent can give consent, on their own page.
        read_only_fields = ("consent_at",)

    def get_parent_name(self, link):
        return person_name(link.parent)


class LearnerSerializer(serializers.ModelSerializer):
    """Everything about a learner. Administrators only."""

    full_name = serializers.CharField(read_only=True)
    classroom_name = serializers.SerializerMethodField()
    guardianships = GuardianshipSerializer(many=True, read_only=True)

    class Meta:
        model = Learner
        fields = (
            "id", "admission_number", "first_name", "middle_name", "last_name", "full_name",
            "gender", "date_of_birth", "kemis_number", "classroom", "classroom_name",
            "status", "admitted_on", "guardianships",
        )

    def get_classroom_name(self, learner):
        return str(learner.classroom) if learner.classroom else ""

    def validate_admission_number(self, value):
        check_not_taken(
            self, "Another learner has this admission number.", admission_number__iexact=value
        )
        return value


class AdmitParentSerializer(serializers.Serializer):
    """The parent on the Add learner form: one who is already here, or a new one."""

    id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="parent", is_active=True), required=False
    )
    first_name = serializers.CharField(max_length=150, required=False)
    last_name = serializers.CharField(max_length=150, required=False)
    phone = serializers.CharField(max_length=20, required=False)
    email = serializers.EmailField(required=False, allow_blank=True)
    relationship = serializers.ChoiceField(choices=Guardianship.Relationship.choices)

    def validate(self, data):
        if "id" in data:
            return data
        missing = {f: "Fill this in." for f in ("first_name", "last_name", "phone") if f not in data}
        if missing:
            raise serializers.ValidationError(missing)
        data["phone"] = clean_phone(data["phone"])
        if not data["phone"]:
            raise serializers.ValidationError({"phone": "Enter a Kenyan mobile number."})
        owner = parents_by_phone().get(data["phone"])
        if owner:
            raise serializers.ValidationError({
                "phone": f"This number belongs to {person_name(owner[0])}. "
                         "If it is the same person, choose Parent already here."
            })
        return data


class AdmitSerializer(serializers.Serializer):
    learner = LearnerSerializer()
    parent = AdmitParentSerializer()


class ClassListSerializer(LearnerSerializer):
    """What a class teacher needs: names and parents' contacts, nothing more."""

    class Meta(LearnerSerializer.Meta):
        fields = (
            "id", "admission_number", "full_name", "gender", "classroom_name", "status",
            "guardianships",
        )


class ChildSerializer(serializers.ModelSerializer):
    """What a parent sees about their own child."""

    full_name = serializers.CharField(source="learner.full_name")
    admission_number = serializers.CharField(source="learner.admission_number")
    status = serializers.CharField(source="learner.get_status_display")
    relationship = serializers.CharField(source="get_relationship_display")
    classroom_name = serializers.SerializerMethodField()
    class_teacher_name = serializers.SerializerMethodField()

    class Meta:
        model = Guardianship
        fields = (
            "id", "full_name", "admission_number", "status", "relationship",
            "classroom_name", "class_teacher_name", "consent_at",
        )

    def get_classroom_name(self, link):
        return str(link.learner.classroom) if link.learner.classroom else ""

    def get_class_teacher_name(self, link):
        classroom = link.learner.classroom
        return person_name(classroom.class_teacher) if classroom else ""


class ConsentSerializer(serializers.Serializer):
    agree = serializers.BooleanField()


class NoticeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notice
        fields = ("id", "title", "body", "audience", "created_at")
