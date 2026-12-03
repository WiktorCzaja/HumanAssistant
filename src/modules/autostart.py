import sys
import subprocess

REGISTRY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "HumanAssistant"


def supported():
    return sys.platform == "win32" and getattr(sys, "frozen", False)


def command():
    return subprocess.list2cmdline([sys.executable])


def is_enabled():
    if not supported():
        return False

    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, REGISTRY_PATH
        ) as key:
            value, kind = winreg.QueryValueEx(key, VALUE_NAME)
            return kind == winreg.REG_SZ and value == command()
    except FileNotFoundError:
        return False


def set_enabled(enabled):
    if not supported():
        raise RuntimeError("Autostart wymaga wersji Windows EXE.")

    import winreg

    with winreg.CreateKeyEx(
        winreg.HKEY_CURRENT_USER,
        REGISTRY_PATH,
        0,
        winreg.KEY_SET_VALUE
    ) as key:

        if enabled:
            winreg.SetValueEx(
                key, VALUE_NAME, 0,
                winreg.REG_SZ, command()
            )
        else:
            try:
                winreg.DeleteValue(key, VALUE_NAME)
            except FileNotFoundError:
                pass
