import os
import stat

from pathlib import Path


def secure_directory(path):

    path = Path(path)

    if os.name == "nt":
        from modules.windows_storage_security import (
            secure_windows_directory
        )
        return secure_windows_directory(path)

    if os.name != "posix":
        raise RuntimeError("Nieobslugiwany system.")

    path.mkdir(mode=0o700, parents=True, exist_ok=True)

    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path, flags)

    try:
        info = os.fstat(fd)

        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Nieprawidlowy katalog.")

        if info.st_uid != os.getuid():
            raise PermissionError("Nieprawidlowy wlasciciel.")

        os.fchmod(fd, 0o700)

    finally:
        os.close(fd)

    return path


def secure_database_file(path):

    path = Path(path)

    if os.name == "nt":
        from modules.windows_storage_security import (
            secure_windows_file
        )
        return secure_windows_file(path)

    flags = (
        os.O_RDWR | os.O_CREAT |
        os.O_NOFOLLOW | os.O_NONBLOCK
    )

    fd = os.open(path, flags, 0o600)

    try:
        info = os.fstat(fd)

        if not stat.S_ISREG(info.st_mode):
            raise PermissionError("Nieprawidlowy plik.")

        if info.st_uid != os.getuid():
            raise PermissionError("Nieprawidlowy wlasciciel.")

        if info.st_nlink != 1:
            raise PermissionError("Wykryto dowiazanie twarde.")

        os.fchmod(fd, 0o600)

    finally:
        os.close(fd)

    return path
