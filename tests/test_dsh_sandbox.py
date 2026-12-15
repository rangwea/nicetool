"""Exercise the real OS filesystem boundary, including child inheritance."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from core.dsh_sandbox import command


@unittest.skipUnless(
    sys.platform == "darwin",
    "macOS sandbox-exec required; Linux uses account integration tests",
)
class SandboxTests(unittest.TestCase):
    def test_own_files_readable_foreign_paths_and_symlinks_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            own = base / "users/1"
            foreign = base / "users/2"
            own.mkdir(parents=True)
            foreign.mkdir()
            (own / "mine").write_text("mine")
            (foreign / "secret").write_text("other-user-secret")
            (own / "escape").symlink_to(foreign / "secret")
            for target, readable in [
                ("mine", True),
                ("../2/secret", False),
                (str(foreign / "secret"), False),
                ("escape", False),
            ]:
                result = subprocess.run(
                    command(["/bin/cat", target], own, []),
                    cwd=own,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(result.returncode == 0, readable, result.stderr)
                if readable:
                    self.assertEqual(result.stdout, b"mine")
                else:
                    self.assertNotIn(b"other-user-secret", result.stdout)
