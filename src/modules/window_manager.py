from PySide6.QtCore import QSize, QObject, QTimer, QEvent
from PySide6.QtWidgets import QMainWindow, QTableWidget


def available_size(window):
    area = window.screen().availableGeometry()
    return QSize(max(1, area.width() - 40), max(1, area.height() - 80))


class WindowFit(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.handle = window.windowHandle()
        self.screen = None
        self.base = window.size()
        module = type(window).__module__.split('.')[-1]
        presets = {'calendar_dialog': (1100, 950), 'medications': (1100, 850),
                   'today_medications': (850, 950)}
        if module in presets:
            self.base = QSize(*presets[module])
        self.large = (isinstance(window, QMainWindow) or
                      self.base.width() >= 1000 or
                      bool(window.findChildren(QTableWidget)))
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self.apply)
        self.handle.screenChanged.connect(self.bind_screen)
        self.bind_screen(window.screen())

    def bind_screen(self, screen):
        if self.screen is not None:
            try:
                self.screen.availableGeometryChanged.disconnect(self.schedule)
            except (RuntimeError, TypeError):
                pass
        self.screen = screen
        if screen is not None:
            screen.availableGeometryChanged.connect(self.schedule)
        self.schedule()

    def schedule(self, *args):
        self.timer.start()

    def apply(self):
        w = self.window
        if not w.isVisible() or w.isMaximized() or w.isFullScreen() or w.isMinimized():
            return
        area = w.screen().availableGeometry()
        limit = available_size(w)
        if self.large:
            factor = max(1.0, min(area.width()/1366, area.height()/720, 1.65))
        else:
            factor = 1.0
        target = QSize(round(self.base.width()*factor), round(self.base.height()*factor))
        w.resize(target.boundedTo(limit))
        frame = w.frameGeometry()
        frame.moveCenter(area.center())
        w.move(frame.topLeft())


def fit_window(window):
    if getattr(window, '_human_window_fit', None) is not None:
        return
    if not window.isVisible() or window.windowHandle() is None:
        QTimer.singleShot(100, window, lambda: _fit_visible(window))
        return
    controller = WindowFit(window)
    window._human_window_fit = controller
    controller.timer.stop()
    controller.apply()


def _fit_visible(window):
    if window.isVisible():
        fit_window(window)
