from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from school.models import Classroom, School

from .login import forget_tries, password_key
from .models import User


class MeSerializer(serializers.ModelSerializer):
    school_name = serializers.SerializerMethodField()
    # Being a class teacher is a link to a class, not a role. The menu needs to know.
    is_class_teacher = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "username", "first_name", "last_name", "role", "school_name", "is_class_teacher",
            "must_change_password",
        )

    def get_school_name(self, user):
        return School.get().name

    def get_is_class_teacher(self, user):
        return user.role == "teacher" and Classroom.objects.filter(class_teacher=user).exists()


class UserSerializer(serializers.ModelSerializer):
    """Used by the administrator to manage staff and parent accounts."""

    # write_only: a password can be sent to Django but is never sent back.
    password = serializers.CharField(write_only=True, required=False, validators=[validate_password])

    two_step = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id", "username", "first_name", "last_name", "email", "phone",
            "role", "is_active", "password", "two_step",
        )
        extra_kwargs = {
            "first_name": {"required": True, "allow_blank": False},
            "last_name": {"required": True, "allow_blank": False},
            "role": {"required": True},
        }

    def get_two_step(self, user):
        return hasattr(user, "two_step") and user.two_step.is_on

    def validate(self, data):
        me = self.context["request"].user
        if self.instance is None and not data.get("password"):
            raise serializers.ValidationError({"password": "Enter a first password."})
        if self.instance and self.instance.is_superuser and not me.is_superuser:
            raise serializers.ValidationError("Only a superuser can change this account.")
        if self.instance == me and "password" in data:
            raise serializers.ValidationError("Use Change password in the menu for your own password.")
        if self.instance == me and (
            data.get("role", me.role) != me.role or not data.get("is_active", True)
        ):
            raise serializers.ValidationError(
                "You can't change your own role or switch off your own account."
            )
        return data

    def create(self, data):
        # create_user scrambles the password. They choose their own at the first login.
        return User.objects.create_user(**data, must_change_password=True)

    def update(self, user, data):
        password = data.pop("password", None)
        if password:
            user.set_password(password)
            user.must_change_password = True
            forget_tries(password_key(user.username))  # ends a pause
        return super().update(user, data)


class PasswordSerializer(serializers.Serializer):
    """Someone changing their own password."""

    # Not needed at the first login: they have just typed the one from the office.
    current_password = serializers.CharField(required=False, trim_whitespace=False)
    new_password = serializers.CharField(max_length=128, trim_whitespace=False)

    def validate(self, data):
        user = self.context["request"].user
        current, new = data.get("current_password", ""), data["new_password"]
        if not user.must_change_password and not user.check_password(current):
            raise serializers.ValidationError({"current_password": "This is not your password now."})
        if user.check_password(new):
            raise serializers.ValidationError({"new_password": "Choose a different password from the old one."})
        try:
            validate_password(new, user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": error.messages})
        return data


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False)
    code = serializers.CharField(max_length=20, required=False, allow_blank=True)


class SecuritySerializer(serializers.Serializer):
    password = serializers.CharField(max_length=128, required=False, trim_whitespace=False)
    code = serializers.CharField(max_length=20, required=False)
