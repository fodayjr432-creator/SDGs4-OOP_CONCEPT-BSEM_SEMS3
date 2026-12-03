from rest_framework import serializers

from apps.students.models import Student

from .models import Credential


class CredentialSerializer(serializers.ModelSerializer):
    credential_id = serializers.IntegerField(read_only=True)
    student_id = serializers.IntegerField()
    credential_type = serializers.ChoiceField(
        choices=Credential.CredentialType.choices
    )
    title = serializers.CharField(max_length=150)
    reference_number = serializers.CharField(max_length=60)
    issue_date = serializers.DateField(required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=Credential.Status.choices,
        required=False,
        default=Credential.Status.ISSUED,
    )
    notes = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
    )
    date_created = serializers.DateTimeField(read_only=True)
    last_updated = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Credential
        fields = (
            "credential_id",
            "student_id",
            "credential_type",
            "title",
            "reference_number",
            "issue_date",
            "status",
            "notes",
            "date_created",
            "last_updated",
        )

    def validate_student_id(self, value):
        if not Student.objects.filter(pk=value).exists():
            raise serializers.ValidationError(
                "The selected student was not found."
            )
        return value

    def get_validators(self):
        # The (student_id, reference_number) uniqueness is enforced by the
        # database constraint and surfaced as HTTP 409 by the view.
        return []

    def validate_reference_number(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "A reference number is required."
            )
        return value

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("A title is required.")
        return value


def serialize_credential(credential):
    return {
        "credential_id": credential.credential_id,
        "student_id": credential.student_id,
        "credential_type": credential.credential_type,
        "title": credential.title,
        "reference_number": credential.reference_number,
        "issue_date": credential.issue_date,
        "status": credential.status,
        "notes": credential.notes,
        "date_created": credential.date_created,
        "last_updated": credential.last_updated,
    }