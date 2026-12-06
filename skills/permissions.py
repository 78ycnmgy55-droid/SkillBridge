from accounts.permissions import GroupModelPermission


class IsMentor(GroupModelPermission):
    message = "Only mentors can create skill offerings."
    group_required = "Mentors"
    permission_required = "skills.add_skilloffering"