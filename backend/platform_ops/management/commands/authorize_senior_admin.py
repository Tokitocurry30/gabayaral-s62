from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from accounts.models import PlatformRoleAssignment
from platform_ops.models import PlatformRoleHistory
from platform_ops.admin_revocation_service import lock_admin_lifecycle


class Command(BaseCommand):
    help = 'Root operator only: appoint or promote an active verified account to Senior Platform Administrator.'

    def add_arguments(self, parser):
        parser.add_argument('--actor-email', required=True)
        parser.add_argument('--target-email', required=True)
        parser.add_argument('--reason', required=True)
        parser.add_argument('--confirm', action='store_true')

    @transaction.atomic
    def handle(self, *args, **options):
        reason = options['reason'].strip()
        if not options['confirm'] or not 1 <= len(reason) <= 4000:
            raise CommandError('Explicit --confirm and a nonempty reason (max 4000 characters) required.')
        lock_admin_lifecycle()
        users = get_user_model().objects
        # Stable lock order for concurrent invocations.
        locked = list(users.select_for_update().filter(email__in=[options['actor_email'], options['target_email']]).order_by('pk'))
        by_email = {u.email: u for u in locked}
        actor = by_email.get(options['actor_email'])
        target = by_email.get(options['target_email'])
        if actor is None or not actor.is_active or not actor.is_superuser:
            raise CommandError('An active Django superuser must be identified as the root actor.')
        if target is None or not target.is_active or not target.is_email_verified or target.registration_pending:
            raise CommandError('Target must be an active verified account with completed registration.')
        if actor.pk == target.pk:
            raise CommandError('Self-elevation is prohibited.')
        assignments = list(PlatformRoleAssignment.objects.select_for_update().filter(user=target).order_by('pk'))
        if any(a.role == 'PLATFORM_DEVELOPER' for a in assignments):
            raise CommandError('Existing Developer assignment requires separate governance review.')
        record = next((a for a in assignments if a.role == 'PLATFORM_ADMIN'), None)
        if record is not None and not record.is_active:
            raise CommandError('Previously revoked Admin assignment requires separate revalidation.')
        if record is not None and record.is_senior:
            raise CommandError('Target already holds Senior authority.')
        previous_active = record is not None
        if record is None:
            record = PlatformRoleAssignment.objects.create(user=target, role='PLATFORM_ADMIN', is_active=True, is_senior=True)
            action = 'APPOINT_SENIOR'
        else:
            record.is_senior = True
            record.save(update_fields=['is_senior'])
            action = 'PROMOTE_SENIOR'
        PlatformRoleHistory.objects.create(assignment=record, actor=actor, actor_role='ROOT_OPERATOR', action=action, previous_active=previous_active, new_active=True, previous_senior=False, new_senior=True, reason=reason)
        self.stdout.write(self.style.SUCCESS(f'{action}: assignment {record.pk}'))
