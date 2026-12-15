"""Supervisor writes below tenant-owned directories without following links."""

import os
import uuid
from pathlib import Path


def write_private(root, relative, content):
    parts = Path(relative).parts
    if (
        not parts
        or Path(relative).is_absolute()
        or any(p in {".", ".."} for p in parts)
    ):
        raise ValueError("Invalid dsh private configuration path")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    temporary = ".nicetool-" + uuid.uuid4().hex
    created = False
    try:
        for part in parts[:-1]:
            try:
                os.mkdir(part, mode=0o700, dir_fd=fd)
            except FileExistsError:
                pass
            child = os.open(
                part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd
            )
            os.close(fd)
            fd = child
        filefd = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=fd,
        )
        created = True
        with os.fdopen(filefd, "w") as stream:
            stream.write(content)
        os.replace(temporary, parts[-1], src_dir_fd=fd, dst_dir_fd=fd)
        created = False
    finally:
        if created:
            os.unlink(temporary, dir_fd=fd)
        os.close(fd)
