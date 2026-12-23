from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from school.models import Classroom, School

from .models import User


class MeSerializer(serializers.ModelSerializer):
    school_name = serializers.SerializerMethodField()
    # Being a class teacher is a link to a class, not a role. The menu needs to know.
    is_class_teacher = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "username", "first_name", "last_name", "role", "school_name", "is_class_teacher",
        )

    def get_school_name(self, user):
        return School.get().name

    def get_is_class_teacher(self, user):
        return user.role == "teacher" and Classroom.objects.filter(class_teacher=user).exists()


class UserSerializer(serializers.ModelSerializer):
    """Used by the administrator to manage staff and parent accounts."""

    # write_only: a password can be sent to Django but is never sent back.
    password = serializers.CharField(write_only=True, required=False, validators=[validate_password])

    class Meta:
        model = User
        fields = (
            "id", "username", "first_name", "last_name", "email", "phone",
            "role", "is_active", "password",
        )
        extra_kwargs = {
            "first_name": {"required": True, "allow_blank": False},
            "last_name": {"required": True, "allow_blank": False},
            "role": {"required": True},
        }

    def validate(self, data):
        me = self.context["request"].user
        if self.instance is None and not data.get("password"):
            raise serializers.ValidationError({"password": "Enter a first password."})
        if self.instance and self.instance.is_superuser and not me.is_superuser:
            raise serializers.ValidationError("Only a superuser can change this account.")
        if self.instance == me and (
            data.get("role", me.role) != me.role or not data.get("is_active", True)
        ):
            raise serializers.ValidationError(
                "You can't change your own role or switch off your own account."
            )
        return data

    def create(self, data):
        return User.objects.create_user(**data)  # create_user scrambles the password

    def update(self, user, data):
        password = data.pop("password", None)
        if password:
            user.set_password(password)
        return super().update(user, data)
