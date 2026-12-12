"""Trusted local operator only; no HTTP execution or production restore."""
import hashlib
import os
import re
import shutil
import subprocess
import uuid
from pathlib import Path
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from platform_ops.models import BackupRecord, RecoveryRecord
from platform_ops.access_service import active_role
from platform_ops.recovery_views import record
from platform_ops.admin_revocation_service import lock_admin_lifecycle
from django.db import transaction


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def local_config():
    d = settings.DATABASES['default']
    if (getattr(settings, 'GABAYARAL_ENVIRONMENT', None) != 'DEVELOPMENT'
            or d['ENGINE'] != 'django.db.backends.postgresql'
            or d.get('HOST') not in ('localhost', '127.0.0.1', '::1')
            or d.get('NAME') != 'gabayaral_dev'):
        raise CommandError('Only the local DEVELOPMENT gabayaral_dev database is supported.')
    if not d.get('USER'):
        raise CommandError('Database user missing.')
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith('PG')}
    env.update(PGHOST=str(d['HOST']), PGPORT=str(d.get('PORT') or 5432), PGUSER=str(d['USER']), PGPASSWORD=str(d.get('PASSWORD') or ''), PGCONNECT_TIMEOUT='10')
    return d, env


def run(tool, args, env):
    executable = shutil.which(tool)
    if not executable:
        raise CommandError(f'{tool} not found on PATH.')
    try:
        result = subprocess.run([executable, *args], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=900)
    except (subprocess.SubprocessError, OSError) as exc:
        raise CommandError(f'{tool} failed; inspect local PostgreSQL permissions and utilities. No success recorded.') from exc
    return result.stdout


class Command(BaseCommand):
    help = 'Create a local development backup or restore an approved backup into a NEW isolated scratch database.'

    def add_arguments(self, parser):
        parser.add_argument('operation', choices=['backup','verify-recovery'])
        parser.add_argument('--actor-email', required=True)
        parser.add_argument('--directory', required=True)
        parser.add_argument('--recovery-id', type=int)
        parser.add_argument('--confirm', action='store_true')

    def handle(self, *args, **o):
        if not o['confirm']:
            raise CommandError('--confirm required.')
        d, env = local_config()
        actor = get_user_model().objects.filter(email__iexact=o['actor_email'], is_active=True).first()
        if actor is None:
            raise CommandError('Active actor required.')
        directory = Path(o['directory']).expanduser().resolve()
        repo = Path(settings.BASE_DIR).resolve().parent
        if directory == repo or repo in directory.parents:
            raise CommandError('Use a private backup directory outside the repository.')
        if not directory.is_dir():
            raise CommandError('Create a private backup directory first.')
        if o['operation']=='backup':
            if not actor.is_superuser:
                raise CommandError('Active Root authority required.')
            ref = 'LOCALPG-' + uuid.uuid4().hex
            path = directory / (ref + '.dump')
            # Unique filename, never overwrite an existing archive.
            with path.open('xb'):
                pass
            try:
                run('pg_dump', ['--no-password','--format=custom','--file',str(path),'--dbname',str(d['NAME'])], env)
                if not path.stat().st_size:
                    raise CommandError('Empty archive.')
                run('pg_restore',['--list',str(path)],env)
                sha = digest(path)
                b = BackupRecord.objects.create(reference=ref,environment='DEVELOPMENT',outcome='SUCCESS',observed_at=timezone.now(),evidence_reference='LOCALPG_SHA256:'+sha,recorded_by=actor)
            except Exception:
                path.unlink(missing_ok=True)
                raise
            self.stdout.write(self.style.SUCCESS(f'Backup {b.pk}: {path.name}; SHA256 {sha}'))
            return
        if not o['recovery_id'] or not active_role(actor.pk,'PLATFORM_DEVELOPER'):
            raise CommandError('Assigned active Developer and --recovery-id required.')
        # Lock the recovery record while the operator executes the approved test.
        with transaction.atomic():
            lock_admin_lifecycle()
            if not active_role(actor.pk, 'PLATFORM_DEVELOPER'):
                raise CommandError('Developer role no longer active.')
            r=RecoveryRecord.objects.select_for_update().filter(pk=o['recovery_id'],assigned_to=actor,environment='DEVELOPMENT',status='PLAN_APPROVED').first()
            if not r or not r.backup_id or not r.authorized_by_id or r.authorized_by_id==actor.pk or not active_role(r.authorized_by_id,'PLATFORM_ADMIN'):
                raise CommandError('Approved local recovery with independent active Administrator required.')
            b=r.backup
            if b.environment!='DEVELOPMENT' or b.outcome!='SUCCESS' or not re.fullmatch(r'LOCALPG-[0-9a-f]{32}',b.reference) or not re.fullmatch(r'LOCALPG_SHA256:[0-9a-f]{64}',b.evidence_reference):
                raise CommandError('Only local command-created archive references are supported.')
            path=directory/(b.reference+'.dump')
            if not path.is_file() or path.is_symlink() or digest(path)!=b.evidence_reference.split(':')[1]:
                raise CommandError('Archive missing or checksum mismatch.')
            run('pg_restore',['--list',str(path)],env)
            scratch='gabayaral_restore_'+uuid.uuid4().hex[:16]
            self.stdout.write(f'New isolated database: {scratch}')
            run('createdb',['--no-password','--maintenance-db',str(d['NAME']),scratch],env)
            # No --clean, --create, or source database target. Never automatically drop a database.
            run('pg_restore',['--no-password','--exit-on-error','--single-transaction','--no-owner','--no-privileges','--dbname',scratch,str(path)],env)
            result=run('psql',['--no-password','--no-psqlrc','--set','ON_ERROR_STOP=1','--tuples-only','--no-align','--dbname',scratch,'--command',"SELECT count(*) FROM public.django_migrations"],env)
            count=int(result.strip())
            if count<=0:
                raise CommandError('Migration table validation failed.')
            old=r.status
            r.status='VALIDATION_SUBMITTED'; r.execution_reference=scratch
            r.validation={'archive_sha256':digest(path),'migration_rows':count,'scratch_database':scratch,'check':'RESTORE_AND_MIGRATION_TABLE_ONLY'}
            r.save(update_fields=['status','execution_reference','validation','updated_at'])
            record(r,actor,'PLATFORM_DEVELOPER','LOCAL_RESTORE_TEST',old,'Isolated restore and migration table check completed; no live restoration.')
        self.stdout.write(self.style.SUCCESS(f'Isolated restore check completed: {scratch}. Full integrity review still required.'))
