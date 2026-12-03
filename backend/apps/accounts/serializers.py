from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.students.models import Student

from .models import StudentAccount, UserProfile


class AdministratorInputSerializer(serializers.Serializer):
    administrator_name = serializers.CharField(max_length=255, trim_whitespace=True)
    username = serializers.CharField(max_length=150, trim_whitespace=True)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_administrator_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter the administrator's full name.")
        return value

    def validate_username(self, value):
        user_model = get_user_model()
        username_field = user_model._meta.get_field(user_model.USERNAME_FIELD)
        try:
            for validator in username_field.validators:
                validator(value)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        if user_model.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already in use.")
        return value

    def validate_email(self, value):
        normalized_email = value.strip().casefold()
        if UserProfile.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError("This email address is already in use.")
        if get_user_model().objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError("This email address is already in use.")
        return normalized_email

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "The passwords do not match."}
            )

        user_model = get_user_model()
        user = user_model(
            username=attrs["username"],
            email=attrs["email"],
        )
        name_parts = attrs["administrator_name"].split(maxsplit=1)
        user.first_name = name_parts[0]
        user.last_name = name_parts[1] if len(name_parts) == 2 else ""
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password": error.messages}
            ) from error
        return attrs


class InitialAdministratorSerializer(AdministratorInputSerializer):
    institution_name = serializers.CharField(max_length=255, trim_whitespace=True)

    def validate_institution_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter the institution name.")
        return value


class AdministratorStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class InstitutionNameSerializer(serializers.Serializer):
    institution_name = serializers.CharField(
        max_length=255,
        trim_whitespace=True,
    )

    def validate_institution_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Enter an institution name.")
        return value


class StaffInputSerializer(AdministratorInputSerializer):
    permissions = serializers.ListField(
        child=serializers.ChoiceField(choices=UserProfile.StaffCapability.choices),
        required=False,
    )


class StaffUpdateSerializer(serializers.Serializer):
    permissions = serializers.ListField(
        child=serializers.ChoiceField(choices=UserProfile.StaffCapability.choices),
        required=False,
    )
    is_active = serializers.BooleanField(required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("Provide permissions or is_active.")
        return attrs


class StudentAccountInputSerializer(serializers.Serializer):
    student_id = serializers.IntegerField(min_value=1)

    def validate_student_id(self, value):
        try:
            student = Student.objects.get(pk=value)
        except Student.DoesNotExist as error:
            raise serializers.ValidationError("The registered student was not found.") from error
        if not student.is_active:
            raise serializers.ValidationError("An inactive student cannot be linked.")
        if StudentAccount.objects.filter(student_id=value).exists():
            raise serializers.ValidationError("This student already has an account.")
        return value

    def validate(self, attrs):
        user_model = get_user_model()
        username = f"derms-student-{attrs['student_id']}"
        if user_model.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError(
                {"student_id": "An account already uses this student identifier."}
            )
        return attrs


def serialize_staff(profile):
    permissions = (
        list(profile.staff_permissions)
        if profile.staff_permissions_configured
        else list(UserProfile.LEGACY_STAFF_CAPABILITIES)
    )
    return {
        "id": profile.user_id,
        "username": profile.user.get_username(),
        "administrator_name": profile.administrator_name,
        "email": profile.email,
        "role": profile.role,
        "permissions": permissions,
        "is_active": profile.user.is_active,
    }


def serialize_administrator(profile):
    return {
        "id": profile.user_id,
        "username": profile.user.get_username(),
        "administrator_name": profile.administrator_name,
        "email": profile.email,
        "role": profile.role,
        "is_active": profile.user.is_active,
    }
