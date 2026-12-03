from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton
)

from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtMultimedia import QSoundEffect
from modules.sound_preferences import play_reminder


class CareNotificationDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        self.setWindowTitle("Przypomnienie opiekuna")

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)

        title = QLabel("Przypomnienie opiekuna")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 26px; font-weight: bold;"
            "color: #246b60;"
        )

        message = QLabel(
            "Nadszedł termin zaplanowanego przypomnienia.\n\n"
            "Otwórz moduł Pomoc opiekuna, "
            "aby sprawdzić harmonogram."
        )

        message.setWordWrap(True)
        message.setAlignment(Qt.AlignmentFlag.AlignCenter)

        button = QPushButton("Rozumiem")
        button.setMinimumHeight(60)
        button.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(message)
        layout.addStretch()
        layout.addWidget(button)

        self.sound = QSoundEffect(self)

        path = (
            Path(__file__).resolve().parent.parent
            / "assets" / "sounds" / "reminder.wav"
        )

        self.sound.setSource(
            QUrl.fromLocalFile(str(path))
        )

        self.sound_timer = QTimer(self)
        self.sound_timer.setSingleShot(True)
        self.sound_timer.timeout.connect(
            lambda: play_reminder(self.sound)
        )

        self.finished.connect(self.sound_timer.stop)
        self.finished.connect(self.sound.stop)

        self.sound_timer.start(1000)
