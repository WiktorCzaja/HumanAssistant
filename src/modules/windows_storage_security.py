import os
import stat

from pathlib import Path


def secure_windows_path(path, directory=True, create=True):

    if os.name != "nt":
        raise RuntimeError("Wymagany system Windows.")

    import win32file
    import win32api
    import win32con
    import win32security
    import pywintypes

    path = Path(path)

    token = win32security.OpenProcessToken(
        win32api.GetCurrentProcess(),
        win32con.TOKEN_QUERY
    )

    try:
        user_sid = win32security.GetTokenInformation(
            token,
            win32security.TokenUser
        )[0]
    finally:
        token.Close()

    system_sid = win32security.ConvertStringSidToSid(
        "S-1-5-18"
    )

    admin_sid = win32security.ConvertStringSidToSid(
        "S-1-5-32-544"
    )

    allowed = {
        win32security.ConvertSidToStringSid(sid)
        for sid in (user_sid, system_sid, admin_sid)
    }

    acl = win32security.ACL()

    for sid in (user_sid, system_sid, admin_sid):

        acl.AddAccessAllowedAceEx(
            win32security.ACL_REVISION,
            0x03 if directory else 0,
            0x1F01FF,
            sid
        )

    descriptor = win32security.SECURITY_DESCRIPTOR()
    descriptor.SetSecurityDescriptorDacl(1, acl, 0)
    descriptor.SetSecurityDescriptorControl(
        0x1000, 0x1000
    )

    attributes = pywintypes.SECURITY_ATTRIBUTES()
    attributes.SECURITY_DESCRIPTOR = descriptor

    if not os.path.lexists(path):

        if not create:
            raise FileNotFoundError("Brak chronionego obiektu.")

        if directory:
            win32file.CreateDirectory(
                str(path), attributes
            )
        else:
            import win32file

            handle = win32file.CreateFile(
                str(path),
                win32con.GENERIC_READ | win32con.GENERIC_WRITE,
                0,
                attributes,
                win32con.CREATE_NEW,
                win32con.FILE_ATTRIBUTE_NORMAL,
                None
            )
            handle.Close()

    info = path.lstat()

    correct_type = (
        stat.S_ISDIR(info.st_mode)
        if directory else
        stat.S_ISREG(info.st_mode)
    )

    if not correct_type:
        raise PermissionError("Nieprawidlowy typ obiektu.")

    if not directory and info.st_nlink != 1:
        raise PermissionError("Wykryto dowiazanie twarde.")

    if info.st_file_attributes & 0x400:
        raise PermissionError("Punkt ponownej analizy.")

    current = win32security.GetNamedSecurityInfo(
        str(path),
        win32security.SE_FILE_OBJECT,
        win32security.OWNER_SECURITY_INFORMATION
        | win32security.DACL_SECURITY_INFORMATION
    )

    owner = win32security.ConvertSidToStringSid(
        current.GetSecurityDescriptorOwner()
    )

    if owner not in allowed:
        raise PermissionError("Nieprawidlowy wlasciciel.")

    control, revision = current.GetSecurityDescriptorControl()

    if directory and not control & 0x1000:
        raise PermissionError("Katalog nie ma chronionej listy DACL.")

    current_acl = current.GetSecurityDescriptorDacl()

    if current_acl is None:
        raise PermissionError("Brak ochrony ACL.")

    user_id = win32security.ConvertSidToStringSid(user_sid)
    user_access = False
    user_inheritance = False

    for index in range(current_acl.GetAceCount()):

        ace = current_acl.GetAce(index)

        if ace[0][0] != 0:
            raise PermissionError("Nieobslugiwana regula ACL.")

        sid = win32security.ConvertSidToStringSid(
            ace[2]
        )

        if sid not in allowed:
            raise PermissionError("Niedozwolony dostep ACL.")

        flags = ace[0][1]
        mask = ace[1]

        if sid == user_id:

            if mask & 0x1F01FF == 0x1F01FF:

                if not flags & 0x08:
                    user_access = True

                if flags & 0x03 == 0x03 and not flags & 0x04:
                    user_inheritance = True

    if not user_access:
        raise PermissionError("Brak pelnego dostepu uzytkownika.")

    if directory and not user_inheritance:
        raise PermissionError("Brak dziedziczenia uprawnien.")

    return path


def secure_windows_directory(path):
    return secure_windows_path(path, directory=True)


def secure_windows_file(path):
    return secure_windows_path(path, directory=False)


def verify_windows_path(path, directory=False):

    return secure_windows_path(
        path,
        directory=directory,
        create=False
    )
