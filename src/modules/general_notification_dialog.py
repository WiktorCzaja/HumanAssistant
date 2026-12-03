from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtMultimedia import QSoundEffect

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton
)


class GeneralNotificationDialog(QDialog):

    def __init__(self, reminder, parent=None):
        super().__init__(parent)

        self.action = "retry"

        self.setWindowTitle(
            "Human Assistant | Przypomnienie"
        )

        self.setWindowFlag(
            Qt.WindowType.WindowStaysOnTopHint,
            True
        )

        self.resize(620, 650)
        self.setMinimumSize(320, 240)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setSpacing(14)

        scheduled = datetime.fromisoformat(
            reminder["scheduled_date"]
            + "T"
            + reminder["scheduled_time"]
        )

        now = datetime.now().replace(
            second=0, microsecond=0
        )

        overdue = scheduled < now

        heading = QLabel(
            "Zaległe przypomnienie"
            if overdue else "Przypomnienie"
        )

        heading.setObjectName("title")
        heading.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        if overdue:
            heading.setStyleSheet(
                "color: #a66b00;"
            )

        layout.addWidget(heading)

        title = QLabel(reminder["title"])
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        title.setStyleSheet(
            "font-size: 26px; font-weight: bold;"
        )

        layout.addWidget(title)

        category = QLabel(reminder["category"])
        category.setTextFormat(Qt.TextFormat.PlainText)
        category.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(category)

        date_label = QLabel(
            "Planowany termin: "
            + scheduled.strftime("%d.%m.%Y %H:%M")
        )

        date_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(date_label)

        if overdue:
            current = QLabel(
                "Aktualny czas: "
                + datetime.now().strftime(
                    "%d.%m.%Y %H:%M"
                )
            )

            current.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            layout.addWidget(current)

        if reminder["description"]:
            description = QLabel(
                reminder["description"]
            )

            description.setTextFormat(
                Qt.TextFormat.PlainText
            )

            description.setWordWrap(True)
            layout.addWidget(description)

        layout.addStretch()

        actions = [
            ("Oznacz jako wykonane", "complete"),
            ("Przypomnij za 10 minut", "snooze"),
            ("Zamknij przypomnienie", "dismiss")
        ]

        for text, action in actions:
            button = QPushButton(text)
            button.setMinimumHeight(55)

            button.clicked.connect(
                lambda checked=False, a=action:
                    self.choose_action(a)
            )

            outer.addWidget(button)

        self.sound = QSoundEffect(self)

        sound_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "sounds"
            / "reminder.wav"
        )

        self.sound.setSource(
            QUrl.fromLocalFile(str(sound_path))
        )

        from modules.sound_preferences import play_reminder

        self.sound_timer = QTimer(self)
        self.sound_timer.setSingleShot(True)
        self.sound_timer.timeout.connect(
            lambda: play_reminder(self.sound)
        )

        self.finished.connect(
            self.sound_timer.stop
        )

        self.finished.connect(self.sound.stop)

        self.sound_timer.start(1000)

    def choose_action(self, action):
        self.action = action
        self.accept()
