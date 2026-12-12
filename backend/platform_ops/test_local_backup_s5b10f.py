from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings
from .management.commands.local_pg_backup import digest, local_config, run


class LocalBackupTests(SimpleTestCase):
    def test_checksum(self):
        with TemporaryDirectory() as d:
            p = Path(d) / 'archive.dump'
            p.write_bytes(b'abc')
            self.assertEqual(digest(p), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

    @override_settings(GABAYARAL_ENVIRONMENT='PRODUCTION')
    def test_production_denied(self):
        with self.assertRaises(CommandError):
            local_config()

    @override_settings(GABAYARAL_ENVIRONMENT='DEVELOPMENT')
    def test_nonlocal_database_denied(self):
        with patch('platform_ops.management.commands.local_pg_backup.settings') as s:
            s.GABAYARAL_ENVIRONMENT = 'DEVELOPMENT'
            s.DATABASES = {'default': {'ENGINE':'django.db.backends.postgresql','HOST':'remote.example.invalid','NAME':'gabayaral_dev'}}
            with self.assertRaises(CommandError):
                local_config()

    @patch('platform_ops.management.commands.local_pg_backup.shutil.which', return_value=None)
    def test_missing_utility(self, which):
        with self.assertRaises(CommandError):
            run('pg_dump', [], {})
