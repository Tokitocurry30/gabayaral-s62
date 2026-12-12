from django.db.models import Q

from schools.models import (
    SchoolMembership,
    SchoolRoleAssignment,
)


def get_school_users(
    school_id,
    search="",
    role="",
    status="",
):

    queryset = SchoolMembership.objects.filter(
        school_id=school_id,
    ).select_related(
        "user",
        "school",
    ).prefetch_related(
        "role_assignments",
    )

    # Search by name or email
    if search:
        queryset = queryset.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__email__icontains=search)
        )

    # Filter by active school role
    if role:
        queryset = queryset.filter(
            role_assignments__role=role,
            role_assignments__is_active=True,
        )

    # Filter by membership status
    if status:
        queryset = queryset.filter(
            status=status,
        )

    return queryset.distinct().order_by(
        "user__email",
        "pk",
    )


def serialize_school_user(membership):

    user = membership.user

    roles = [
        assignment.role
        for assignment in membership.role_assignments.all()
        if assignment.is_active
    ]

    return {
        "membership_id": membership.pk,
        "user_id": user.pk,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.get_full_name(),
        "roles": roles,
        "membership_status": membership.status,
        "is_active": user.is_active,
        "date_joined": membership.created_at.isoformat(),
    }