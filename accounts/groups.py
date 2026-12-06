from django.contrib.auth.models import Group, Permission

from .models import User


ROLE_GROUP_ASSIGNMENTS = {
    "Learners": (User.Role.LEARNER, User.Role.BOTH),
    "Mentors": (User.Role.MENTOR, User.Role.BOTH),
}


GROUP_PERMISSIONS = {
    "Learners": (
        ("skills", "view_skillcategory"),
        ("skills", "view_skill"),
        ("skills", "view_skilloffering"),
        ("bookings", "add_booking"),
        ("bookings", "view_booking"),
        ("bookings", "change_booking"),
        ("bookings", "delete_booking"),
        ("reviews", "add_review"),
        ("reviews", "view_review"),
        ("reviews", "change_review"),
        ("reviews", "delete_review"),
    ),
    "Mentors": (
        ("skills", "view_skillcategory"),
        ("skills", "view_skill"),
        ("skills", "view_skilloffering"),
        ("skills", "add_skilloffering"),
        ("skills", "change_skilloffering"),
        ("skills", "delete_skilloffering"),
        ("bookings", "view_booking"),
        ("bookings", "change_booking"),
        ("reviews", "view_review"),
    ),
}


def ensure_role_groups():
    groups = {}
    for name, permissions in GROUP_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=name)
        permission_list = []
        for app_label, codename in permissions:
            permission = Permission.objects.filter(
                content_type__app_label=app_label,
                codename=codename,
            ).first()
            if permission:
                permission_list.append(permission)
        group.permissions.set(permission_list)
        groups[name] = group
    return groups


def assign_role_groups(user):
    groups = ensure_role_groups()
    selected_names = {
        name
        for name, roles in ROLE_GROUP_ASSIGNMENTS.items()
        if user.role in roles
    }
    role_groups = list(groups.values())
    user.groups.remove(*(group for group in role_groups if group.name not in selected_names))
    user.groups.add(*(groups[name] for name in selected_names))
