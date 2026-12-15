"""OS-enforced filesystem boundary inherited by dsh and all its subprocesses."""

import ctypes
import json
import os
import sys
from pathlib import Path


def command(argv, root, readonly):
    root = str(Path(root).resolve())
    readonly = [str(Path(p).resolve()) for p in readonly if Path(p).exists()]
    if sys.platform == "darwin":
        # Keep the OS runtime accessible, fence all user-controlled data trees.
        allowed = [root, *readonly]
        exceptions = " ".join(
            f"(require-not (subpath {json.dumps(p)}))" for p in allowed
        )
        rules = [
            "(version 1)",
            "(allow default)",
            f'(deny file-write* (require-all (require-not (subpath {json.dumps(root)})) (require-not (literal "/dev/null"))))',
        ]
        for parent in [
            "/Users",
            "/private/tmp",
            "/private/var/folders",
            "/var/lib",
            "/app",
            str(Path(root).parent),
            str(Path(__file__).resolve().parents[1]),
        ]:
            rules.append(
                f'(deny file-read-data file-write* (require-all (subpath "{parent}") {exceptions}))'
            )
        for p in readonly:
            rules.append(f"(deny file-write* (subpath {json.dumps(p)}))")
        policy = Path(root) / "sandbox.sb"
        policy.write_text("\n".join(rules))
        return ["/usr/bin/sandbox-exec", "-f", str(policy), *argv]
    raise RuntimeError(
        "Linux isolation requires a provisioned tenant account; macOS requires sandbox-exec"
    )


if __name__ == "__main__":
    if sys.argv[1] == "--account":
        uid, gid = int(sys.argv[2]), int(sys.argv[3])
        if uid <= 0 or gid <= 0:
            raise RuntimeError("dsh requires an unprivileged account")
        # uvloop cannot pass Popen credential kwargs. Drop credentials in this
        # isolated trusted launcher before executing any tenant-controlled code.
        if os.geteuid() == 0:
            os.setgroups([])
            os.setresgid(gid, gid, gid)
            os.setresuid(uid, uid, uid)
        if (
            os.getresuid() != (uid, uid, uid)
            or os.getresgid() != (gid, gid, gid)
            or os.getgroups()
        ):
            raise RuntimeError("dsh account credentials were not dropped correctly")
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(38, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "Cannot set dsh no_new_privs")

        class CapHeader(ctypes.Structure):
            _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

        class CapData(ctypes.Structure):
            _fields_ = [
                ("effective", ctypes.c_uint32),
                ("permitted", ctypes.c_uint32),
                ("inheritable", ctypes.c_uint32),
            ]

        if libc.capset(ctypes.byref(CapHeader(0x20080522, 0)), (CapData * 2)()) != 0:
            raise OSError(ctypes.get_errno(), "Cannot clear dsh process capabilities")
        os.umask(0o077)
        os.execvpe(sys.argv[4], sys.argv[4:], os.environ)
    else:
        raise RuntimeError("Expected --account for Linux dsh launch")
