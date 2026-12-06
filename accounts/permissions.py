from django.contrib.auth.mixins import UserPassesTestMixin
from rest_framework.permissions import BasePermission

from .groups import ROLE_GROUP_ASSIGNMENTS


def user_has_group_permission(user, group_name, permission_required):
    if not user.is_authenticated or group_name not in ROLE_GROUP_ASSIGNMENTS:
        return False
    if user.role not in ROLE_GROUP_ASSIGNMENTS[group_name]:
        return False

    group = user.groups.filter(name=group_name).first()
    if group is None:
        return False

    app_label, codename = permission_required.split(".", 1)
    if not group.permissions.filter(
        content_type__app_label=app_label,
        codename=codename,
    ).exists():
        return False

    return user.has_perm(permission_required)


class GroupPermissionRequiredMixin(UserPassesTestMixin):
    group_required = None
    permission_required = None
    raise_exception = True

    def test_func(self):
        return user_has_group_permission(
            self.request.user,
            self.group_required,
            self.permission_required,
        )


class AnyGroupPermissionRequiredMixin(UserPassesTestMixin):
    group_permissions = ()
    raise_exception = True

    def test_func(self):
        return any(
            user_has_group_permission(self.request.user, group_name, permission)
            for group_name, permission in self.group_permissions
        )


class GroupModelPermission(BasePermission):
    group_required = None
    permission_required = None

    def has_permission(self, request, view):
        return user_has_group_permission(
            request.user,
            self.group_required,
            self.permission_required,
        )


class AnyGroupModelPermission(BasePermission):
    group_permissions = ()

    def has_permission(self, request, view):
        return any(
            user_has_group_permission(request.user, group_name, permission)
            for group_name, permission in self.group_permissions
        )