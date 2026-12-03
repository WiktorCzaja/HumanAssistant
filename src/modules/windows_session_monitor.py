import sys
import ctypes

from ctypes import wintypes
from PySide6.QtCore import QAbstractNativeEventFilter

from modules.windows_session_events import (
    lock_reason,
    WM_POWERBROADCAST,
    PBT_POWERSETTINGCHANGE,
    GUID_CONSOLE_DISPLAY_STATE
)


class WindowsSessionMonitor(QAbstractNativeEventFilter):

    def __init__(self, callback):

        super().__init__()

        self.callback = callback

    def nativeEventFilter(self, event_type, message):

        if sys.platform != "win32":
            return False, 0

        if bytes(event_type) not in (
            b"windows_generic_MSG",
            b"windows_dispatcher_MSG"
        ):
            return False, 0

        msg = wintypes.MSG.from_address(int(message))

        display_state = None

        if (
            msg.message == WM_POWERBROADCAST
            and msg.wParam == PBT_POWERSETTINGCHANGE
            and msg.lParam
        ):
            address = int(msg.lParam)

            guid = ctypes.string_at(address, 16)

            length = ctypes.c_uint32.from_address(
                address + 16
            ).value

            if (
                guid == GUID_CONSOLE_DISPLAY_STATE.bytes_le
                and length == 4
            ):
                display_state = ctypes.c_uint32.from_address(
                    address + 20
                ).value

        reason = lock_reason(
            msg.message,
            msg.wParam,
            display_state
        )

        if reason:
            self.callback(reason)

        return False, 0


class WindowsNotifications:

    def __init__(self, hwnd):

        if sys.platform != "win32":
            raise RuntimeError("Wymagany system Windows.")

        self.hwnd = hwnd
        self.power_handle = None
        self.session_registered = False

        self.user32 = ctypes.WinDLL(
            "user32", use_last_error=True
        )

        self.wtsapi32 = ctypes.WinDLL(
            "wtsapi32", use_last_error=True
        )

        register = self.wtsapi32.WTSRegisterSessionNotification
        register.argtypes = [wintypes.HWND, wintypes.DWORD]
        register.restype = wintypes.BOOL

        unregister = self.wtsapi32.WTSUnRegisterSessionNotification
        unregister.argtypes = [wintypes.HWND]
        unregister.restype = wintypes.BOOL

        power = self.user32.RegisterPowerSettingNotification
        power.argtypes = [
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD
        ]
        power.restype = wintypes.HANDLE

        unpower = self.user32.UnregisterPowerSettingNotification
        unpower.argtypes = [wintypes.HANDLE]
        unpower.restype = wintypes.BOOL

        try:

            self.session_registered = bool(register(hwnd, 0))

            if not self.session_registered:
                raise ctypes.WinError(ctypes.get_last_error())

            guid = (ctypes.c_ubyte * 16).from_buffer_copy(
                GUID_CONSOLE_DISPLAY_STATE.bytes_le
            )

            self.power_handle = power(
                hwnd, ctypes.byref(guid), 0
            )

            if not self.power_handle:
                raise ctypes.WinError(ctypes.get_last_error())

        except Exception:
            self.close()
            raise

    def close(self):

        if self.power_handle:
            self.user32.UnregisterPowerSettingNotification(
                self.power_handle
            )
            self.power_handle = None

        if self.session_registered:
            self.wtsapi32.WTSUnRegisterSessionNotification(
                self.hwnd
            )
            self.session_registered = False
