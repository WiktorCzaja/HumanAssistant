
import time

from PySide6.QtCore import (
    QObject,
    QTimer,
    QEvent,
    Signal,
    Slot
)

from PySide6.QtWidgets import QApplication
import sys

if sys.platform.startswith("linux"):
    from PySide6.QtDBus import QDBusConnection
else:
    QDBusConnection = None

from modules.document_security_config import (
    AUTO_LOCK_SECONDS
)

from modules.document_repository import (
    get_vault_settings
)

from modules.document_vault import (
    require_valid_master_key
)


def session_clock():

    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)

    return time.monotonic()


def sleep_offset():

    if hasattr(time, "CLOCK_BOOTTIME"):
        return (
            time.clock_gettime(time.CLOCK_BOOTTIME)
            - time.monotonic()
        )

    return None


class DocumentSession(QObject):

    unlocked = Signal()
    locked = Signal(str)

    ACTIVITY_EVENTS = {
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseButtonDblClick,
        QEvent.Type.KeyPress,
        QEvent.Type.Wheel,
        QEvent.Type.TouchBegin
    }

    def __init__(self, parent=None):

        super().__init__(parent)

        self._master_key = None
        self._last_activity = None
        self._sleep_offset = None
        self._closed = False
        self._activity_root = None

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.check_timeout)

        self._application = QApplication.instance()

        if self._application is None:
            raise RuntimeError(
                "Sesja wymaga uruchomionej aplikacji Qt."
            )

        self._application.installEventFilter(self)
        self._application.aboutToQuit.connect(self.close)

        self._windows_monitor = None
        self._windows_notifications = None

        self._sleep_bus = None
        self._sleep_connected = False

        if QDBusConnection is not None:
            self._sleep_bus = QDBusConnection.systemBus()

            self._sleep_connected = self._sleep_bus.connect(
                "org.freedesktop.login1",
                "/org/freedesktop/login1",
                "org.freedesktop.login1.Manager",
                "PrepareForSleep",
                self,
                "1on_prepare_for_sleep(bool)"
            )

    @Slot(bool)
    def on_prepare_for_sleep(self, sleeping):

        if self.is_unlocked():

            self.lock(
                "Sejf zablokowano z powodu "
                "uśpienia komputera."
            )


    def is_unlocked(self):

        return self._master_key is not None


    def open_session(self, master_key):

        if self._closed:
            raise RuntimeError(
                "Sesja została zakończona."
            )

        settings = get_vault_settings()

        if settings is None:
            raise ValueError("Sejf nie istnieje.")

        require_valid_master_key(master_key, settings)

        if sys.platform == "win32":
            self.start_windows_monitor()

        self._sleep_offset = sleep_offset()
        self._master_key = master_key
        self._last_activity = session_clock()

        self._timer.start()

        self.unlocked.emit()


    def start_windows_monitor(self):

        if self._windows_monitor is not None:
            return

        from modules.windows_session_monitor import (
            WindowsSessionMonitor,
            WindowsNotifications
        )

        parent = self.parent()

        if parent is None or not hasattr(parent, "winId"):
            raise RuntimeError("Brak okna aplikacji.")

        monitor = WindowsSessionMonitor(self.lock)

        notifications = WindowsNotifications(
            int(parent.winId())
        )

        try:
            self._application.installNativeEventFilter(monitor)
        except Exception:
            notifications.close()
            raise

        self._windows_monitor = monitor
        self._windows_notifications = notifications


    def stop_windows_monitor(self):

        if self._windows_monitor is not None:
            self._application.removeNativeEventFilter(
                self._windows_monitor
            )
            self._windows_monitor = None

        if self._windows_notifications is not None:
            self._windows_notifications.close()
            self._windows_notifications = None


    def get_master_key(self):

        self.check_timeout()

        if not self.is_unlocked():
            raise ValueError("Sejf jest zablokowany.")

        return self._master_key


    def register_activity(self):

        if not self.is_unlocked():
            return

        self.check_timeout()

        if self.is_unlocked():
            self._last_activity = session_clock()


    def remaining_seconds(self):

        if not self.is_unlocked():
            return 0

        elapsed = session_clock() - self._last_activity

        return max(0, AUTO_LOCK_SECONDS - elapsed)


    def check_timeout(self):

        if not self.is_unlocked():
            return

        current_offset = sleep_offset()

        if (
            current_offset is not None
            and self._sleep_offset is not None
            and current_offset - self._sleep_offset >= 0.5
        ):
            self.lock(
                "Sejf zablokowano z powodu "
                "uśpienia komputera."
            )
            return

        if self.remaining_seconds() <= 0:

            self.lock(
                "Sejf zablokowano po 5 minutach bezczynności."
            )


    def lock(self, reason="Sejf został zablokowany."):

        was_unlocked = self.is_unlocked()

        self._timer.stop()
        self._sleep_offset = None

        self._master_key = None
        self._last_activity = None

        if was_unlocked:
            self.locked.emit(reason)


    def set_activity_root(self, widget):

        self._activity_root = widget


    def belongs_to_vault(self, watched):

        root = self._activity_root

        if root is None:
            return False

        current = watched

        while current is not None:

            if current is root:
                return True

            current = current.parent()

        return False


    def eventFilter(self, watched, event):

        if not self.is_unlocked():
            return False

        if event.type() not in self.ACTIVITY_EVENTS:
            return False

        inside_vault = self.belongs_to_vault(watched)

        self.check_timeout()

        if not self.is_unlocked():
            return inside_vault

        if inside_vault:
            self.register_activity()

            if not self.is_unlocked():
                return True

        return False


    def close(self):

        if self._closed:
            return

        self._closed = True
        self._activity_root = None

        self.lock("Sesja sejfu została zakończona.")
        self.stop_windows_monitor()

        if self._sleep_connected:

            self._sleep_bus.disconnect(
                "org.freedesktop.login1",
                "/org/freedesktop/login1",
                "org.freedesktop.login1.Manager",
                "PrepareForSleep",
                self,
                "1on_prepare_for_sleep(bool)"
            )

            self._sleep_connected = False

        self._application.removeEventFilter(self)

        try:
            self._application.aboutToQuit.disconnect(
                self.close
            )
        except (RuntimeError, TypeError):
            pass
