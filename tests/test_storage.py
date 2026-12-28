import tempfile
from pathlib import Path
from unittest import TestCase, mock

import storage
from controller import Controller


class StorageTests(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.old = self.root / 'legacy'
        self.old.mkdir()
        self.base = self.root / '程序 空格'
        for name in storage.FILES:
            (self.old / name).write_bytes(name.encode())
        for name, value in [('anchor', self.old), ('defaults', [self.base])]:
            patch = mock.patch.object(storage, name, return_value=value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_upgrade_relocate_restart_reset(self):
        first = storage.current()
        self.assertEqual(first, self.base / '用户数据')
        self.assertTrue((first / '目录说明.txt').exists())
        for name in storage.FILES:
            self.assertEqual((first / name).read_bytes(), (self.old / name).read_bytes())
        other = storage.migrate(first, self.root / '新位置')
        self.assertEqual(storage.current(), other)
        (other / 'presets.json').write_bytes(b'[]')
        restored = storage.use_default(other)
        self.assertEqual(storage.current(), restored)
        self.assertNotEqual(restored, first)
        self.assertEqual((restored / 'presets.json').read_bytes(), b'[]')
        self.assertEqual((first / 'presets.json').read_bytes(), b'presets.json')

    def test_rollback(self):
        first = storage.current()
        for name in ('save_json', 'shutil.disk_usage'):
            with mock.patch('storage.' + name, side_effect=PermissionError), self.assertRaises(OSError):
                storage.migrate(first, self.root / 'target')
            self.assertEqual(first, storage.current())
        with mock.patch('storage.shutil.disk_usage', return_value=mock.Mock(free=1)), self.assertRaises(OSError):
            storage.migrate(first, self.root / 'target')
        self.assertEqual(first, storage.current())

    def test_missing_folder(self):
        storage.current().rename(self.root / 'offline')
        with self.assertRaises(OSError):
            storage.current()

    def test_recovery_stays_discoverable(self):
        journal = self.old / 'recovery.json'
        journal.write_bytes(b'{}')
        self.assertEqual(storage.current(), self.old)
        with self.assertRaises(OSError):
            storage.migrate(self.old, self.base)
        journal.unlink()
        new = storage.current()
        c = Controller('source', new, None, recovery_only=True, journal_dir=self.old)
        journal.write_bytes(b'{}')
        self.assertTrue(c.active)
        self.assertEqual(storage.current(), new)
