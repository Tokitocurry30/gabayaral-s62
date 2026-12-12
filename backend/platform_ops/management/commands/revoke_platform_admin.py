from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from platform_ops.admin_revocation_service import revoke_admin, RevocationError


class Command(BaseCommand):
    help = 'Trusted Root operator: revoke an Administrator assignment with last-admin protection.'

    def add_arguments(self, parser):
        parser.add_argument('--actor-email', required=True)
        parser.add_argument('--assignment-id', required=True, type=int)
        parser.add_argument('--reason', required=True)
        parser.add_argument('--confirm', action='store_true')

    def handle(self, *args, **options):
        reason = options['reason'].strip()
        if not options['confirm'] or not 1 <= len(reason) <= 4000 or not 1 <= options['assignment_id'] <= 9223372036854775807:
            raise CommandError('Valid assignment ID, reason and --confirm required.')
        actor = get_user_model().objects.filter(email=options['actor_email'], is_active=True, is_superuser=True).first()
        if actor is None:
            raise CommandError('Active Root actor required.')
        try:
            record = revoke_admin(actor.pk, options['assignment_id'], reason, root=True)
        except RevocationError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f'REVOKE_ADMIN: assignment {record.pk}'))
