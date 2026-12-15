"""Linux tenant accounts and root-owned traversal guards; no Landlock required."""

import errno
import fcntl
import grp
import os
import pwd
import stat
import subprocess
from pathlib import Path


def account(user_id, search_only, base=200000):
    if os.geteuid() != 0:
        raise RuntimeError("Linux dsh account isolation requires a root supervisor")
    if type(user_id) is not int or not 0 < user_id < (2**31 - base) // 2:
        raise ValueError("Invalid platform user ID for dsh account")
    identity = base + user_id * 2 + int(search_only)
    name = f"ntdsh-{user_id}-{'s' if search_only else 'w'}"
    # Account tools lock passwd/group themselves; serialize the combined lookup
    # and provisioning operation across both pools and supervisor processes.
    with open("/run/nicetool-dsh-accounts.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            existing = pwd.getpwuid(identity)
        except KeyError:
            existing = None
        if existing and (existing.pw_name != name or existing.pw_gid != identity):
            raise RuntimeError(f"dsh UID {identity} is occupied by another account")
        try:
            group = grp.getgrgid(identity)
        except KeyError:
            group = None
        if group and group.gr_name != name:
            raise RuntimeError(f"dsh GID {identity} is occupied by another group")
        if not group:
            subprocess.run(
                ["/usr/sbin/groupadd", "--gid", str(identity), name],
                check=True,
                capture_output=True,
            )
        if not existing:
            subprocess.run(
                [
                    "/usr/sbin/useradd",
                    "--no-create-home",
                    "--no-user-group",
                    "--no-log-init",
                    "--uid",
                    str(identity),
                    "--gid",
                    str(identity),
                    "--home-dir",
                    "/nonexistent",
                    "--shell",
                    "/usr/sbin/nologin",
                    name,
                ],
                check=True,
                capture_output=True,
            )
    return identity, identity


def _traversal_acl(path, gid):
    # Only explicitly provisioned tenant groups may list these ancestors.
    # Other system users retain traversal only; no tenant receives write access.
    subprocess.run(
        [
            "/usr/bin/setfacl",
            "-m",
            f"u::rwx,g::--x,o::--x,g:{gid}:r-x,m::r-x",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


def private_root(guard, uid, gid):
    guard = Path(guard)
    if guard.is_symlink():
        raise RuntimeError("dsh tenant guard cannot be a symlink")
    base = guard.parent.parent
    if guard.parent.is_symlink():
        raise RuntimeError("dsh users directory cannot be a symlink")
    base.mkdir(parents=True, exist_ok=True)
    os.chown(base, 0, 0)
    _traversal_acl(base, gid)
    if base.name == "search":
        _traversal_acl(base.parent, gid)
    # Previous shared-instance stores must remain supervisor-only.
    for entry in base.iterdir():
        if entry.name in {"users", "search"} or entry.is_symlink():
            continue
        os.chown(entry, 0, 0, follow_symlinks=False)
        entry.chmod(0o700 if entry.is_dir() else 0o600)
    guard.parent.mkdir(parents=True, exist_ok=True)
    os.chown(guard.parent, 0, 0)
    _traversal_acl(guard.parent, gid)
    guard.mkdir(exist_ok=True)
    os.chown(guard, 0, gid)
    # Attachment storage opens its own ancestor directory read-only.
    # The private primary group may read/traverse, but cannot change this guard.
    guard.chmod(0o750)
    data = guard / "data"
    if data.is_symlink():
        raise RuntimeError("dsh tenant data cannot be a symlink")
    data.mkdir(exist_ok=True, mode=0o700)
    # Migrate only this user's previous private instance, never shared history.
    for item in guard.iterdir():
        if item.name == "data":
            continue
        if item.is_symlink() and os.readlink(item) == str(Path("data") / item.name):
            continue  # root-owned compatibility alias from an earlier migration
        destination = data / item.name
        if destination.exists() or destination.is_symlink():
            raise RuntimeError("Conflicting legacy dsh data; manual migration required")
        item.rename(destination)
        # Existing Session cwd/workspace records may retain the previous path.
        # Keep a root-owned alias so those paths remain usable by this UID only.
        item.symlink_to(
            Path("data") / item.name, target_is_directory=destination.is_dir()
        )
    os.chown(data, uid, gid)
    data.chmod(0o700)
    return data


def own_tree(root, uid, gid):
    """Use directory/file descriptors so chmod cannot follow a swapped link."""
    for _directory, dirs, files, dirfd in os.fwalk(root, follow_symlinks=False):
        os.fchown(dirfd, uid, gid)
        os.fchmod(dirfd, 0o700)
        for name in dirs + files:
            info = os.stat(name, dir_fd=dirfd, follow_symlinks=False)
            if stat.S_ISLNK(info.st_mode):
                os.chown(name, uid, gid, dir_fd=dirfd, follow_symlinks=False)
            elif stat.S_ISREG(info.st_mode):
                # Hard links could alias files outside this tenant tree.
                if info.st_nlink != 1:
                    raise RuntimeError(
                        "Hard-linked files are not allowed in dsh private storage"
                    )
                try:
                    fd = os.open(
                        name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dirfd
                    )
                except OSError as exc:
                    if exc.errno in {errno.ELOOP, errno.ENOENT}:
                        continue
                    raise
                try:
                    actual = os.fstat(fd)
                    if not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1:
                        raise RuntimeError("Unsafe file in dsh private storage")
                    os.fchown(fd, uid, gid)
                    os.fchmod(fd, 0o600 | (actual.st_mode & 0o111))
                finally:
                    os.close(fd)


def validate_runtime():
    if os.geteuid() != 0:
        raise RuntimeError(
            "Linux dsh requires root supervisor to switch tenant UID/GID"
        )
    for tool in ["useradd", "groupadd"]:
        if not Path("/usr/sbin", tool).is_file():
            raise RuntimeError(f"Linux dsh requires /usr/sbin/{tool} (passwd package)")
    if not Path("/usr/bin/setfacl").is_file():
        raise RuntimeError(
            "Linux dsh image attachments require /usr/bin/setfacl (acl package)"
        )
