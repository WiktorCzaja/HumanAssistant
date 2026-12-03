from pathlib import Path
from datetime import datetime
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtMultimedia import QSoundEffect

from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton
)


class ReminderDialog(QDialog):

    def __init__(self, medication, parent=None):
        super().__init__(parent)

        self.medication = medication
        self.action = "dismiss"

        self.setWindowTitle(
            "Human Assistant | Przypomnienie"
        )

        self.resize(600, 550)
        self.setMinimumSize(320, 240)

        self.setWindowFlag(
            Qt.WindowType.WindowStaysOnTopHint,
            True
        )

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
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(15)

        overdue = medication.get("overdue", False)

        title = QLabel(
            "Pominięte przypomnienie"
            if overdue
            else "Przypomnienie o leku"
        )

        if overdue:
            title.setStyleSheet("color: #a65b00;")
        title.setObjectName("title")
        title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(title)

        hour = QLabel(
            medication["scheduled_time"]
        )

        hour.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        hour.setStyleSheet("""
            font-size: 48px;
            font-weight: bold;
            color: #246b60;
        """)

        layout.addWidget(hour)

        subtitle = QLabel(
            "Planowana godzina przyjęcia"
        )
        subtitle.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(subtitle)

        if overdue:
            current = QLabel(
                "Aktualna godzina: "
                + datetime.now().strftime("%H:%M")
            )

            current.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            current.setStyleSheet("""
                font-size: 20px;
                font-weight: bold;
                color: #a65b00;
            """)

            layout.addWidget(current)

            self.resize(600, 650)

        name = QLabel(medication["name"])
        name.setTextFormat(
            Qt.TextFormat.PlainText
        )
        name.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        name.setWordWrap(True)
        name.setStyleSheet("""
            font-size: 28px;
            font-weight: bold;
        """)

        layout.addWidget(name)

        strength = (
            medication["strength"] + " " +
            medication["strength_unit"]
        ).strip()

        details = QLabel(
            "Moc: " + strength + "\n"
            "Dawkowanie: " + medication["dosage"]
        )

        details.setTextFormat(
            Qt.TextFormat.PlainText
        )

        details.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        details.setWordWrap(True)
        layout.addWidget(details)

        layout.addStretch()

        buttons = [
            ("Otwórz dzisiejsze leki", "open"),
            ("Przypomnij za 10 minut", "snooze"),
            ("Zamknij przypomnienie", "dismiss")
        ]

        for label, action in buttons:
            button = QPushButton(label)
            button.setMinimumHeight(60)
            button.setAutoDefault(False)

            if action == "open":
                button.setStyleSheet("""
                    QPushButton {
                        background-color: #246b60;
                        color: white;
                        font-weight: bold;
                        border-radius: 8px;
                    }
                    QPushButton:hover {
                        background-color: #194d45;
                    }
                    QPushButton:focus {
                        border: 3px solid #20352f;
                    }
                """)

            button.clicked.connect(
                lambda checked=False, a=action:
                self.choose_action(a)
            )

            outer.addWidget(button)

        warning = QLabel(
            (
                "Brak potwierdzenia przyjęcia leku. "
                "Nie przyjmuj podwójnej dawki w celu "
                "uzupełnienia pominiętej. "
                "Postępuj zgodnie z zaleceniami lekarza."
                if overdue
                else
                "Stosuj leki zgodnie z zaleceniami lekarza."
            )
        )

        warning.setWordWrap(True)
        warning.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(warning)

        self.sound = QSoundEffect(self)

        sound_path = (
            Path(__file__).resolve().parent.parent
            / "assets" / "sounds" / "reminder.wav"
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
        self.sound_timer.start(1000)

        self.finished.connect(self.sound_timer.stop)
        self.finished.connect(self.sound.stop)

    def choose_action(self, action):
        self.action = action
        self.accept()
