import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from core.dsh_accounts import account, own_tree, validate_runtime
from core.dsh_files import write_private


class AccountBoundaryTests(unittest.TestCase):
    def test_non_root_supervisor_is_rejected(self):
        with patch("core.dsh_accounts.os.geteuid", return_value=1234):
            with self.assertRaises(RuntimeError):
                validate_runtime()
            with self.assertRaises(RuntimeError):
                account(1, False)

    def test_invalid_platform_identity_is_rejected(self):
        with patch("core.dsh_accounts.os.geteuid", return_value=0):
            for value in [True, 0, -1, 2**31]:
                with self.subTest(value=value), self.assertRaises(ValueError):
                    account(value, False)

    def test_supervisor_writes_do_not_follow_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "outside").mkdir()
            (root / "outside/secret").write_text("unchanged")
            (root / "own").mkdir()
            (root / "own/link").symlink_to(root / "outside", target_is_directory=True)
            with self.assertRaises(OSError):
                write_private(root / "own", "link/secret", "bad")
            (root / "own/target").symlink_to(root / "outside/secret")
            write_private(root / "own", "target", "own config")
            self.assertEqual((root / "outside/secret").read_text(), "unchanged")
            self.assertFalse((root / "own/target").is_symlink())

    def test_ownership_does_not_follow_symlink_and_rejects_hardlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root / "outside"
            outside.write_text("unchanged")
            outside.chmod(0o644)
            own = root / "own"
            own.mkdir()
            (own / "link").symlink_to(outside)
            own_tree(own, os.getuid(), os.getgid())
            self.assertEqual(outside.stat().st_mode & 0o777, 0o644)
            os.link(outside, own / "hardlink")
            with self.assertRaises(RuntimeError):
                own_tree(own, os.getuid(), os.getgid())
