from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.accounts.models import UserProfile
from apps.accounts.permissions import IsInstitutionStaffOrAdministrator
from apps.audit.models import AuditEvent

from .models import Credential
from .serializers import CredentialSerializer, serialize_credential


def _is_administrator(request):
    return (
        request.user.account_profile.role
        == UserProfile.Role.INSTITUTION_ADMIN
    )


def _audit(request, event_type, action, credential_id):
    AuditEvent.objects.create(
        user=request.user,
        username=request.user.get_username(),
        user_role=request.user.account_profile.role,
        event_type=event_type,
        action=action,
        target_model="Credential",
        target_id=str(credential_id),
        http_method=request.method,
        endpoint=request.path,
        ip_address=request.META.get("REMOTE_ADDR"),
        success=True,
    )


@api_view(["GET", "POST"])
@permission_classes([IsInstitutionStaffOrAdministrator])
def credentials(request):
    if request.method == "GET":
        queryset = Credential.objects.all()
        student_id = request.query_params.get("student")
        if student_id:
            queryset = queryset.filter(student_id=student_id)
        return Response([serialize_credential(item) for item in queryset])

    if not _is_administrator(request):
        return Response(
            {"error": "Only institution administrators can add credentials."},
            status=status.HTTP_403_FORBIDDEN,
        )
    serializer = CredentialSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            credential = serializer.save()
    except IntegrityError:
        return Response(
            {
                "error": "A credential with that reference already exists "
                "for this student."
            },
            status=status.HTTP_409_CONFLICT,
        )
    _audit(
        request,
        AuditEvent.EventType.CREATE,
        "Created academic credential",
        credential.credential_id,
    )
    return Response(
        serialize_credential(credential),
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET", "PUT", "DELETE"])
@permission_classes([IsInstitutionStaffOrAdministrator])
def credential_detail(request, credential_id):
    try:
        credential = Credential.objects.get(pk=credential_id)
    except Credential.DoesNotExist as error:
        raise NotFound("Credential not found.") from error

    if request.method == "GET":
        return Response(serialize_credential(credential))

    if not _is_administrator(request):
        return Response(
            {"error": "Only institution administrators can change credentials."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if request.method == "PUT":
        serializer = CredentialSerializer(credential, data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                credential = serializer.save()
        except IntegrityError:
            return Response(
                {
                    "error": "A credential with that reference already exists "
                    "for this student."
                },
                status=status.HTTP_409_CONFLICT,
            )
        _audit(
            request,
            AuditEvent.EventType.UPDATE,
            "Updated academic credential",
            credential.credential_id,
        )
        return Response(serialize_credential(credential))

    credential.delete()
    _audit(
        request,
        AuditEvent.EventType.DELETE,
        "Deleted academic credential",
        credential_id,
    )
    return Response(status=status.HTTP_204_NO_CONTENT)