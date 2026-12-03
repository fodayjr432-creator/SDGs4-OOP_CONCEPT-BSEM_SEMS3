from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone
from datetime import timedelta
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import (
    api_view,
    permission_classes,
    throttle_classes,
)
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import (
    Institution,
    StudentAccount,
    UserProfile,
    student_for_user,
    student_id_for_user,
    student_username,
)
from .permissions import (
    CanManageStudentAccounts,
    IsInstitutionAdministrator,
    IsInstitutionStaffOrAdministrator,
)
from .serializers import (
    AdministratorInputSerializer,
    AdministratorStatusSerializer,
    InitialAdministratorSerializer,
    InstitutionNameSerializer,
    StaffInputSerializer,
    StaffUpdateSerializer,
    StudentAccountInputSerializer,
    serialize_administrator,
    serialize_staff,
)
from .throttles import LoginRateThrottle, RegistrationRateThrottle, StudentLoginThrottle
from apps.audit.models import AuditEvent, UserSession


def _create_administrator(validated_data, institution):
    User = get_user_model()
    name_parts = validated_data["administrator_name"].split(maxsplit=1)
    user = User.objects.create_user(
        username=validated_data["username"],
        email=validated_data["email"],
        password=validated_data["password"],
        first_name=name_parts[0],
        last_name=name_parts[1] if len(name_parts) == 2 else "",
    )
    profile = UserProfile.objects.create(
        user=user,
        institution=institution,
        administrator_name=validated_data["administrator_name"],
        email=validated_data["email"],
        role=UserProfile.Role.INSTITUTION_ADMIN,
    )
    return profile


def _check_account_uniqueness(validated_data):
    User = get_user_model()
    errors = {}
    if User.objects.filter(username__iexact=validated_data["username"]).exists():
        errors["username"] = "This username is already in use."
    if User.objects.filter(email__iexact=validated_data["email"]).exists():
        errors["email"] = "This email address is already in use."
    if errors:
        raise ValidationError(errors)


def _record_student_login_failure(request, student_identifier):
    AuditEvent.objects.create(
        user=None,
        username=student_identifier.strip().casefold()[:150],
        user_role="student",
        event_type=AuditEvent.EventType.LOGIN_FAILED,
        action="Failed student login attempt",
        http_method=request.method,
        endpoint=request.path,
        ip_address=request.META.get("REMOTE_ADDR"),
        success=False,
    )


def _student_login_failure_limit_reached(request, student_identifier):
    now = timezone.now()
    attempts = AuditEvent.objects.filter(
        event_type=AuditEvent.EventType.LOGIN_FAILED,
        endpoint=request.path,
        timestamp__gte=now - timedelta(hours=1),
    )
    identifier = student_identifier.strip().casefold()[:150]
    identity_failures = attempts.filter(username=identifier).count()
    ip_address = request.META.get("REMOTE_ADDR")
    ip_failures = attempts.filter(ip_address=ip_address).count() if ip_address else 0
    return identity_failures >= 5 or ip_failures >= 20


@api_view(["GET"])
@permission_classes([AllowAny])
def registration_status(request):
    is_open = not UserProfile.objects.filter(
        role=UserProfile.Role.INSTITUTION_ADMIN
    ).exists()
    return Response({"registration_open": is_open})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RegistrationRateThrottle])
def register_initial_administrator(request):
    serializer = InitialAdministratorSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    try:
        with transaction.atomic():
            institution, _ = Institution.objects.get_or_create(
                is_singleton=True,
                defaults={"name": data["institution_name"]},
            )
            institution = Institution.objects.select_for_update().get(
                pk=institution.pk
            )
            if UserProfile.objects.filter(
                role=UserProfile.Role.INSTITUTION_ADMIN
            ).exists():
                return Response(
                    {"error": "Initial administrator registration is closed."},
                    status=status.HTTP_409_CONFLICT,
                )
            _check_account_uniqueness(data)
            if institution.name != data["institution_name"]:
                institution.name = data["institution_name"]
                institution.save(update_fields=["name"])
            profile = _create_administrator(data, institution)
    except IntegrityError:
        return Response(
            {"error": "Registration could not be completed. Check the account details."},
            status=status.HTTP_409_CONFLICT,
        )

    return Response(
        {
            "detail": "Institution administrator registered. Sign in to continue.",
            "institution": institution.name,
            "account": serialize_administrator(profile),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginRateThrottle])
def login(request):
    username = request.data.get("username")
    password = request.data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return Response({"error": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

    user = authenticate(request, username=username, password=password)
    profile = (
        UserProfile.objects.select_related("institution")
        .filter(user_id=getattr(user, "pk", None))
        .first()
        if user is not None
        else None
    )
    ip = request.META.get("REMOTE_ADDR")
    if user is None or not user.is_active or profile is None:
        AuditEvent.objects.create(
            user=None,
            username=username if isinstance(username, str) else "",
            user_role="",
            event_type=AuditEvent.EventType.LOGIN_FAILED,
            action="Failed login attempt",
            http_method=request.method,
            endpoint=request.path,
            ip_address=ip,
            success=False,
        )
        return Response({"error": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

    existing_token = Token.objects.filter(user=user).first()
    token_max_age = timedelta(hours=12)
    if (
        existing_token is not None
        and timezone.now() - existing_token.created > token_max_age
    ):
        existing_token.delete()
        existing_token = None
    token = existing_token or Token.objects.create(user=user)
    AuditEvent.objects.create(
        user=user,
        username=user.get_username(),
        user_role=profile.role,
        event_type=AuditEvent.EventType.LOGIN_SUCCESS,
        action="User logged in",
        http_method=request.method,
        endpoint=request.path,
        ip_address=ip,
        success=True,
    )
    UserSession.objects.create(
        user=user,
        username=user.get_username(),
        login_at=timezone.now(),
        status=UserSession.Status.ACTIVE,
        ip_address=ip,
        last_activity_at=timezone.now(),
    )
    return Response(
        {
            "token": token.key,
            "username": user.get_username(),
            "role": profile.role,
            "permissions": (
                list(profile.staff_permissions)
                if profile.staff_permissions_configured
                else list(UserProfile.LEGACY_STAFF_CAPABILITIES)
            ) if profile.role == UserProfile.Role.STAFF else [],
            "administrator_name": profile.administrator_name,
            "institution": profile.institution.name,
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginRateThrottle, StudentLoginThrottle])
def student_login(request):
    full_name = request.data.get("full_name")
    student_identifier = request.data.get("student_id")
    student_identifier = (
        student_identifier.strip()
        if isinstance(student_identifier, str)
        else ""
    )
    if _student_login_failure_limit_reached(request, student_identifier):
        _record_student_login_failure(request, student_identifier)
        return Response(
            {"error": "Too many sign-in attempts. Try again later."},
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )
    if (
        {"password", "confirm_password"}.intersection(request.data)
        or not isinstance(full_name, str)
        or not isinstance(request.data.get("student_id"), str)
        or not full_name.strip()
        or not student_identifier
        or len(full_name) > 121
        or len(student_identifier) > 30
    ):
        _record_student_login_failure(request, student_identifier)
        return Response({"error": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

    from apps.students.models import Student

    student = Student.objects.filter(
        admission_number__iexact=student_identifier,
        is_active=True,
    ).first()
    normalized_name = " ".join(full_name.split()).casefold()
    expected_name = (
        " ".join(f"{student.first_name} {student.last_name}".split()).casefold()
        if student is not None
        else None
    )
    if student is None or normalized_name != expected_name:
        _record_student_login_failure(request, student_identifier)
        return Response({"error": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)

    # The academic student record is the source of identity. Establish the
    # minimal Django user required to hold the API token lazily, without
    # requiring an administrator to provision a StudentAccount.
    username = student_username(student.student_id)
    user, _created = get_user_model().objects.get_or_create(
        username=username,
        defaults={
            "first_name": student.first_name,
            "last_name": student.last_name,
            "is_active": True,
        },
    )
    user.first_name = student.first_name
    user.last_name = student.last_name
    user.is_active = True
    user.set_unusable_password()
    user.save(
        update_fields=["first_name", "last_name", "is_active", "password"]
    )

    token = Token.objects.filter(user=user).first()
    if token is not None and timezone.now() - token.created > timedelta(hours=12):
        token.delete()
        token = None
    token = token or Token.objects.create(user=user)
    now = timezone.now()
    AuditEvent.objects.create(
        user=user,
        username=user.get_username(),
        user_role="student",
        event_type=AuditEvent.EventType.LOGIN_SUCCESS,
        action="Student logged in",
        http_method=request.method,
        endpoint=request.path,
        ip_address=request.META.get("REMOTE_ADDR"),
        success=True,
    )
    UserSession.objects.create(
        user=user,
        username=user.get_username(),
        login_at=now,
        status=UserSession.Status.ACTIVE,
        ip_address=request.META.get("REMOTE_ADDR"),
        last_activity_at=now,
    )
    return Response(
        {
            "token": token.key,
            "username": user.get_username(),
            "role": "student",
            "student_id": student.student_id,
            "admission_number": student.admission_number,
            "student_name": f"{student.first_name} {student.last_name}".strip(),
            "institution": Institution.objects.values_list("name", flat=True).first(),
        }
    )


@api_view(["GET", "POST"])
@permission_classes([IsInstitutionAdministrator])
def staff_accounts(request):
    if request.method == "GET":
        profiles = UserProfile.objects.filter(
            institution=request.user.account_profile.institution,
            role=UserProfile.Role.STAFF,
        ).select_related("user")
        return Response([serialize_staff(profile) for profile in profiles])

    serializer = StaffInputSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    try:
        with transaction.atomic():
            institution = Institution.objects.select_for_update().get(
                pk=request.user.account_profile.institution_id
            )
            _check_account_uniqueness(data)
            name_parts = data["administrator_name"].split(maxsplit=1)
            user = get_user_model().objects.create_user(
                username=data["username"],
                email=data["email"],
                password=data["password"],
                first_name=name_parts[0],
                last_name=name_parts[1] if len(name_parts) == 2 else "",
            )
            profile = UserProfile.objects.create(
                user=user,
                institution=institution,
                administrator_name=data["administrator_name"],
                email=data["email"],
                role=UserProfile.Role.STAFF,
                staff_permissions=data.get("permissions", []),
                staff_permissions_configured=True,
            )
    except IntegrityError:
        return Response({"error": "The staff account could not be created."}, status=409)
    AuditEvent.objects.create(
        user=request.user,
        username=request.user.get_username(),
        user_role=UserProfile.Role.INSTITUTION_ADMIN,
        event_type=AuditEvent.EventType.CREATE,
        action="Created staff account",
        target_model="UserProfile",
        target_id=str(profile.user_id),
        details={
            "permissions": list(profile.staff_permissions)
            if profile.staff_permissions_configured
            else list(UserProfile.LEGACY_STAFF_CAPABILITIES)
        },
        http_method=request.method,
        endpoint=request.path,
        ip_address=request.META.get("REMOTE_ADDR"),
        success=True,
    )
    return Response(serialize_staff(profile), status=status.HTTP_201_CREATED)


@api_view(["PATCH"])
@permission_classes([IsInstitutionAdministrator])
def staff_account_detail(request, user_id):
    serializer = StaffUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        profile = UserProfile.objects.select_related("user").get(
            user_id=user_id,
            institution=request.user.account_profile.institution,
            role=UserProfile.Role.STAFF,
        )
    except UserProfile.DoesNotExist as error:
        raise NotFound("Staff account not found.") from error

    previous_permissions = (
        list(profile.staff_permissions)
        if profile.staff_permissions_configured
        else list(UserProfile.LEGACY_STAFF_CAPABILITIES)
    )
    previous_active = profile.user.is_active
    changes = serializer.validated_data
    if "permissions" in changes:
        profile.staff_permissions = changes["permissions"]
        profile.staff_permissions_configured = True
        profile.save(update_fields=["staff_permissions", "staff_permissions_configured"])
    if "is_active" in changes:
        profile.user.is_active = changes["is_active"]
        profile.user.save(update_fields=["is_active"])
    new_permissions = (
        list(profile.staff_permissions)
        if profile.staff_permissions_configured
        else list(UserProfile.LEGACY_STAFF_CAPABILITIES)
    )
    if previous_permissions != new_permissions:
        AuditEvent.objects.create(
            user=request.user,
            username=request.user.get_username(),
            user_role=UserProfile.Role.INSTITUTION_ADMIN,
            event_type=AuditEvent.EventType.UPDATE,
            action="Changed staff permissions",
            target_model="UserProfile",
            target_id=str(profile.user_id),
            details={
                "previous_permissions": previous_permissions,
                "new_permissions": new_permissions,
            },
            http_method=request.method,
            endpoint=request.path,
            ip_address=request.META.get("REMOTE_ADDR"),
            success=True,
        )
    if "is_active" in changes:
        AuditEvent.objects.create(
            user=request.user,
            username=request.user.get_username(),
            user_role=UserProfile.Role.INSTITUTION_ADMIN,
            event_type=(AuditEvent.EventType.ACCOUNT_ACTIVATED if changes["is_active"] else AuditEvent.EventType.ACCOUNT_DEACTIVATED),
            action="Changed staff account status",
            target_model="UserProfile",
            target_id=str(profile.user_id),
            details={
                "previous_is_active": previous_active,
                "new_is_active": profile.user.is_active,
            },
            http_method=request.method,
            endpoint=request.path,
            ip_address=request.META.get("REMOTE_ADDR"),
            success=True,
        )
    return Response(serialize_staff(profile))


@api_view(["GET", "POST", "DELETE"])
@permission_classes([IsInstitutionStaffOrAdministrator])
def student_account(request, student_id):
    permission = CanManageStudentAccounts()
    if not permission.has_permission(request, None):
        return Response({"error": permission.message}, status=403)
    if request.method == "DELETE":
        if not request.user.account_profile.role == UserProfile.Role.INSTITUTION_ADMIN:
            return Response({"error": "Only institution administrators can revoke student accounts."}, status=403)
        account = StudentAccount.objects.select_related("user").filter(
            student_id=student_id
        ).first()
        if account is None:
            raise NotFound("Student account not found.")
        Token.objects.filter(user=account.user).delete()
        account.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if request.method == "GET":
        account = StudentAccount.objects.select_related("user").filter(student_id=student_id).first()
        if account is None:
            raise NotFound("Student account not found.")
        return Response({"student_id": student_id, "is_active": account.user.is_active})

    if {"password", "confirm_password"}.intersection(request.data):
        return Response(
            {"error": "Student login accounts do not use passwords."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    serializer = StudentAccountInputSerializer(data={"student_id": student_id})
    serializer.is_valid(raise_exception=True)
    from apps.students.models import Student

    student = Student.objects.get(pk=student_id)
    username = f"derms-student-{student_id}"
    try:
        with transaction.atomic():
            user = get_user_model().objects.create_user(
                username=username,
                password=None,
                first_name=student.first_name,
                last_name=student.last_name,
            )
            StudentAccount.objects.create(user=user, student_id=student_id)
    except IntegrityError:
        return Response({"error": "The student already has an account."}, status=409)
    AuditEvent.objects.create(
        user=request.user,
        username=request.user.get_username(),
        user_role=request.user.account_profile.role,
        event_type=AuditEvent.EventType.CREATE,
        action="Created student login account",
        target_model="StudentAccount",
        target_id=str(student_id),
        http_method=request.method,
        endpoint=request.path,
        ip_address=request.META.get("REMOTE_ADDR"),
        success=True,
    )
    return Response({"student_id": student_id, "is_active": user.is_active}, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    session = UserSession.objects.filter(user=request.user, status=UserSession.Status.ACTIVE).order_by("-login_at").first()
    if session is not None:
        session.logout_at = timezone.now()
        session.last_activity_at = timezone.now()
        session.save()
    user_role = UserProfile.objects.filter(user=request.user).values_list(
        "role", flat=True
    ).first()
    if user_role is None and student_id_for_user(request.user) is not None:
        user_role = "student"
    AuditEvent.objects.create(
        user=request.user,
        username=request.user.get_username(),
        user_role=user_role or "",
        event_type=AuditEvent.EventType.LOGOUT,
        action="User logged out",
        http_method=request.method,
        endpoint=request.path,
        ip_address=request.META.get("REMOTE_ADDR"),
        success=True,
    )
    return Response({"detail": "Logged out."})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_user(request):
    user = request.user
    try:
        profile = user.account_profile
    except UserProfile.DoesNotExist:
        profile = None

    student = student_for_user(user)
    if profile is None and student is not None:
        if not student.is_active:
            return Response({"error": "The student record is unavailable."}, status=403)
        return Response(
            {
                "id": user.pk,
                "username": user.get_username(),
                "is_active": user.is_active,
                "is_staff": False,
                "role": "student",
                "student_id": student.student_id,
                "admission_number": student.admission_number,
                "student_name": f"{student.first_name} {student.last_name}".strip(),
                "institution": Institution.objects.values_list("name", flat=True).first(),
            }
        )

    return Response(
        {
            "id": user.pk,
            "username": user.get_username(),
            "is_active": user.is_active,
            "is_staff": user.is_staff,
            "role": profile.role if profile else None,
            "permissions": (
                list(profile.staff_permissions)
                if profile.staff_permissions_configured
                else list(UserProfile.LEGACY_STAFF_CAPABILITIES)
            ) if profile and profile.role == UserProfile.Role.STAFF else [],
            "administrator_name": profile.administrator_name if profile else None,
            "institution": profile.institution.name if profile else None,
        }
    )


@api_view(["PATCH"])
@permission_classes([IsInstitutionAdministrator])
def institution_detail(request):
    serializer = InstitutionNameSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    with transaction.atomic():
        institution = Institution.objects.select_for_update().get(
            pk=request.user.account_profile.institution_id
        )
        institution.name = serializer.validated_data["institution_name"]
        institution.save(update_fields=["name"])

    return Response({"institution": institution.name})


@api_view(["GET", "POST"])
@permission_classes([IsInstitutionAdministrator])
def administrators(request):
    if request.method == "GET":
        profiles = UserProfile.objects.filter(
            institution=request.user.account_profile.institution,
            role=UserProfile.Role.INSTITUTION_ADMIN,
        ).select_related("user")
        return Response([serialize_administrator(profile) for profile in profiles])

    serializer = AdministratorInputSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            institution = Institution.objects.select_for_update().get(
                pk=request.user.account_profile.institution_id
            )
            _check_account_uniqueness(serializer.validated_data)
            profile = _create_administrator(serializer.validated_data, institution)
    except IntegrityError:
        return Response(
            {"error": "The administrator could not be created. Check the account details."},
            status=status.HTTP_409_CONFLICT,
        )
    return Response(
        serialize_administrator(profile),
        status=status.HTTP_201_CREATED,
    )


@api_view(["PATCH"])
@permission_classes([IsInstitutionAdministrator])
def administrator_detail(request, user_id):
    serializer = AdministratorStatusSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    requested_active = serializer.validated_data["is_active"]

    try:
        with transaction.atomic():
            institution = Institution.objects.select_for_update().get(
                pk=request.user.account_profile.institution_id
            )
            profile = (
                UserProfile.objects.select_related("user")
                .select_for_update()
                .get(
                    user_id=user_id,
                    institution=institution,
                    role=UserProfile.Role.INSTITUTION_ADMIN,
                )
            )
            if not requested_active:
                if profile.user_id == request.user.pk:
                    return Response(
                        {"error": "You cannot deactivate your own administrator account."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                active_admins = UserProfile.objects.filter(
                    institution=institution,
                    role=UserProfile.Role.INSTITUTION_ADMIN,
                    user__is_active=True,
                ).count()
                if profile.user.is_active and active_admins <= 1:
                    return Response(
                        {"error": "At least one active administrator must remain."},
                        status=status.HTTP_409_CONFLICT,
                    )
            profile.user.is_active = requested_active
            profile.user.save(update_fields=["is_active"])
    except UserProfile.DoesNotExist as error:
        raise NotFound("Administrator not found.") from error

    return Response(serialize_administrator(profile))
