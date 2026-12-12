from django.db import connection, transaction
from accounts.models import PlatformRoleAssignment
from django.contrib.auth import get_user_model
from .models import PlatformRoleHistory


def lock_admin_lifecycle():
    # Transaction-scoped PostgreSQL lock shared by supported Admin lifecycle writers.
    if connection.vendor != 'postgresql':
        raise RuntimeError('Administrator lifecycle requires PostgreSQL.')
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s)', [731028103])


class RevocationError(Exception):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


@transaction.atomic
def revoke_admin(actor_id, assignment_id, reason, *, root=False):
    lock_admin_lifecycle()
    records = list(PlatformRoleAssignment.objects.select_for_update().filter(role='PLATFORM_ADMIN').order_by('pk'))
    user_ids = {r.user_id for r in records} | {actor_id}
    users = {u.pk: u for u in get_user_model().objects.select_for_update().filter(pk__in=user_ids).order_by('pk')}
    actor = users.get(actor_id)
    effective = [r for r in records if r.is_active and users[r.user_id].is_active]
    if not actor or not actor.is_active or (root and not actor.is_superuser) or (not root and not any(r.user_id == actor_id and r.is_senior for r in effective)):
        raise RevocationError('Senior Administrator or Root authority required.', 403)
    record = next((r for r in records if r.pk == assignment_id), None)
    if record is None:
        raise RevocationError('Administrator assignment not found.', 404)
    if record.user_id == actor_id:
        raise RevocationError('Independent revocation required.', 403)
    if not record.is_active:
        raise RevocationError('Assignment already inactive.', 409)
    remaining = [r for r in effective if r.pk != record.pk]
    if not remaining:
        raise RevocationError('Cannot remove the final active Administrator.', 409)
    if record.is_senior and not any(r.is_senior for r in remaining):
        raise RevocationError('Cannot remove the final active Senior Administrator.', 409)
    previous_senior = record.is_senior
    record.is_active = False
    record.is_senior = False
    record.save(update_fields=['is_active','is_senior'])
    PlatformRoleHistory.objects.create(assignment=record, actor=actor, actor_role='ROOT_OPERATOR' if root else 'SENIOR_PLATFORM_ADMIN', action='REVOKE_ADMIN', previous_active=True, new_active=False, previous_senior=previous_senior, new_senior=False, reason=reason)
    return record
