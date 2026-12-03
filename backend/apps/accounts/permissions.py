from rest_framework.permissions import BasePermission, SAFE_METHODS

from .models import UserProfile


def get_user_profile(user):
    if not user or not user.is_authenticated:
        return None
    try:
        return user.account_profile
    except UserProfile.DoesNotExist:
        return None


def has_staff_capability(user, capability):
    profile = get_user_profile(user)
    if profile is None or not user.is_active:
        return False
    if profile.role == UserProfile.Role.INSTITUTION_ADMIN:
        return True
    if profile.role != UserProfile.Role.STAFF:
        return False
    permissions = profile.staff_permissions
    if not profile.staff_permissions_configured:
        permissions = UserProfile.LEGACY_STAFF_CAPABILITIES
    if capability in permissions:
        return True
    implied_capabilities = {
        UserProfile.StaffCapability.VIEW_STUDENTS: {
            UserProfile.StaffCapability.MANAGE_STUDENTS,
            UserProfile.StaffCapability.MANAGE_STUDENT_ACCOUNTS,
        },
        UserProfile.StaffCapability.VIEW_RESULTS: {
            UserProfile.StaffCapability.MANAGE_RESULTS,
        },
        UserProfile.StaffCapability.VIEW_PROGRAMMES: {
            UserProfile.StaffCapability.MANAGE_STUDENTS,
            UserProfile.StaffCapability.MANAGE_STUDENT_ACCOUNTS,
            UserProfile.StaffCapability.MANAGE_PROGRAMMES,
            UserProfile.StaffCapability.VIEW_ACADEMICS,
        },
        UserProfile.StaffCapability.VIEW_ACADEMICS: {
            UserProfile.StaffCapability.MANAGE_MODULES,
            UserProfile.StaffCapability.MANAGE_EXAMINATIONS,
            UserProfile.StaffCapability.MANAGE_QUESTIONS,
        },
    }
    return bool(implied_capabilities.get(capability, set()).intersection(permissions))


class CapabilityPermission(BasePermission):
    read_capability = None
    write_capability = None

    def has_permission(self, request, view):
        capability = (
            self.read_capability
            if request.method in SAFE_METHODS
            else self.write_capability
        )
        return bool(capability and has_staff_capability(request.user, capability))


class CanAccessStudents(CapabilityPermission):
    message = "Student access is not included in this account's permissions."
    read_capability = UserProfile.StaffCapability.VIEW_STUDENTS
    write_capability = UserProfile.StaffCapability.MANAGE_STUDENTS

    def has_permission(self, request, view):
        if request.method == "DELETE":
            return has_staff_capability(
                request.user,
                UserProfile.StaffCapability.DELETE_STUDENTS,
            )
        return super().has_permission(request, view)


class CanAccessResults(CapabilityPermission):
    message = "Result access is not included in this account's permissions."
    read_capability = UserProfile.StaffCapability.VIEW_RESULTS
    write_capability = UserProfile.StaffCapability.MANAGE_RESULTS

    def has_permission(self, request, view):
        if request.method == "DELETE":
            return has_staff_capability(
                request.user,
                UserProfile.StaffCapability.DELETE_RESULTS,
            )
        return super().has_permission(request, view)


class CanViewAcademics(CapabilityPermission):
    message = "Academic data access is not included in this account's permissions."
    read_capability = UserProfile.StaffCapability.VIEW_ACADEMICS


class CanManageProgrammes(CapabilityPermission):
    message = "Programme management permission is required."
    read_capability = UserProfile.StaffCapability.VIEW_PROGRAMMES
    write_capability = UserProfile.StaffCapability.MANAGE_PROGRAMMES

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return super().has_permission(request, view) or has_staff_capability(
                request.user,
                UserProfile.StaffCapability.MANAGE_PROGRAMMES,
            )
        return has_staff_capability(request.user, self.write_capability)


class CanManageModules(CapabilityPermission):
    message = "Module management permission is required."
    read_capability = UserProfile.StaffCapability.VIEW_ACADEMICS
    write_capability = UserProfile.StaffCapability.MANAGE_MODULES

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return super().has_permission(request, view) or has_staff_capability(
                request.user,
                UserProfile.StaffCapability.MANAGE_MODULES,
            )
        return has_staff_capability(request.user, self.write_capability)


class CanManageExaminations(CapabilityPermission):
    message = "Examination management permission is required."
    read_capability = UserProfile.StaffCapability.VIEW_ACADEMICS
    write_capability = UserProfile.StaffCapability.MANAGE_EXAMINATIONS

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return super().has_permission(request, view) or has_staff_capability(
                request.user,
                UserProfile.StaffCapability.MANAGE_EXAMINATIONS,
            )
        return has_staff_capability(request.user, self.write_capability)


class CanManageQuestions(CapabilityPermission):
    message = "Question management permission is required."
    read_capability = UserProfile.StaffCapability.VIEW_ACADEMICS
    write_capability = UserProfile.StaffCapability.MANAGE_QUESTIONS

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return super().has_permission(request, view) or has_staff_capability(
                request.user,
                UserProfile.StaffCapability.MANAGE_QUESTIONS,
            )
        return has_staff_capability(request.user, self.write_capability)


class CanViewReports(CapabilityPermission):
    message = "Report access is not included in this account's permissions."
    read_capability = UserProfile.StaffCapability.VIEW_REPORTS


class CanViewDashboard(CapabilityPermission):
    message = "Dashboard access is not included in this account's permissions."
    read_capability = UserProfile.StaffCapability.VIEW_DASHBOARD


class CanViewAuditLogs(CapabilityPermission):
    message = "Audit log access is not included in this account's permissions."
    read_capability = UserProfile.StaffCapability.VIEW_AUDIT_LOGS


class CanManageStudentAccounts(CapabilityPermission):
    message = "Student account management permission is required."
    read_capability = UserProfile.StaffCapability.MANAGE_STUDENT_ACCOUNTS
    write_capability = UserProfile.StaffCapability.MANAGE_STUDENT_ACCOUNTS


class IsLinkedStudent(BasePermission):
    message = "An active linked student account is required."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated or not request.user.is_active:
            return False
        if UserProfile.objects.filter(user_id=request.user.pk).exists():
            return False
        try:
            student_account = request.user.student_account
        except AttributeError:
            return False
        from apps.students.models import Student

        return Student.objects.filter(
            pk=student_account.student_id,
            is_active=True,
        ).exists()


class IsInstitutionAdministrator(BasePermission):
    message = "Institution administrator access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and UserProfile.objects.filter(
                user_id=user.pk,
                role=UserProfile.Role.INSTITUTION_ADMIN,
            ).exists()
        )


class IsInstitutionUser(BasePermission):
    message = "An active institution account is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and UserProfile.objects.filter(user_id=user.pk).exists()
        )


class IsInstitutionStaffOrAdministrator(IsInstitutionUser):
    message = "Institution staff or administrator access is required."


class IsInstitutionAdministratorOrReadOnly(IsInstitutionUser):
    message = "Only institution administrators can change this record."

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return bool(
            request.method in SAFE_METHODS
            and has_staff_capability(
                request.user,
                UserProfile.StaffCapability.VIEW_ACADEMICS,
            )
            or request.method not in SAFE_METHODS
            and has_staff_capability(
                request.user,
                UserProfile.StaffCapability.MANAGE_EXAMINATIONS,
            )
        )
