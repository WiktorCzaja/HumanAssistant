from modules.accessibility import load_preferences
import sqlite3

from datetime import date, datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QWidget, QLabel, QPushButton,
    QScrollArea, QProgressBar, QMessageBox
)

from modules.medication_history import init_history
from modules.medication_intake import (
    get_today_medications,
    confirm_intake,
    cancel_intake
)


class TodayMedicationsDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        init_history()

        self.setWindowTitle(
            "Human Assistant | Dzisiejsze leki"
        )
        screen = self.screen().availableGeometry()
        self.resize(min(850, screen.width() - 40), min(950, screen.height() - 80))
        from modules.window_manager import fit_window
        from PySide6.QtCore import QTimer as FitTimer
        FitTimer.singleShot(0, self, lambda: fit_window(self))
        self.setMinimumSize(600, 500)

        self.current_date = date.today()

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        title = QLabel("Dzisiejsze leki")
        title.setObjectName("title")
        title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(title)

        self.date_label = QLabel()
        self.date_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(self.date_label)

        self.counter = QLabel()
        self.counter.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.counter.setStyleSheet(
            "font-size: 24px; font-weight: bold;"
        )
        layout.addWidget(self.counter)

        self.progress = QProgressBar()
        self.progress.setMinimumHeight(30)
        self.progress.setTextVisible(True)
        self.progress.setStyleSheet("""
            QProgressBar {
                background-color: white;
                border: 2px solid #b8d0c8;
                border-radius: 8px;
                text-align: center;
                color: #20352f;
            }

            QProgressBar::chunk {
                background-color: #8bc4b5;
                border-radius: 5px;
            }
        """)

        if load_preferences()["high_contrast"]:
            self.progress.setStyleSheet("""
                QProgressBar {
                    background-color: #151515;
                    color: white;
                    border: 2px solid white;
                    text-align: center;
                }
                QProgressBar::chunk {
                    background-color: #246b60;
                }
            """)

        layout.addWidget(self.progress)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)

        self.content = QWidget()
        self.cards = QVBoxLayout(self.content)
        self.cards.setSpacing(12)

        self.scroll.setWidget(self.content)
        layout.addWidget(self.scroll, 1)

        warning = QLabel(
            "Brak potwierdzenia nie oznacza, "
            "że lek nie został przyjęty.\n"
            "Nie przyjmuj dodatkowej dawki "
            "na podstawie informacji z programu."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        history = QPushButton("Historia przyjmowania")
        history.setMinimumHeight(50)
        history.clicked.connect(self.open_history)
        layout.addWidget(history)

        bottom = QHBoxLayout()

        refresh = QPushButton("Odśwież harmonogram")
        refresh.clicked.connect(self.load_medications)
        bottom.addWidget(refresh)

        back = QPushButton("Powrót")
        back.clicked.connect(self.accept)
        bottom.addWidget(back)

        layout.addLayout(bottom)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_date)
        self.timer.start(30000)

        self.load_medications()

    def check_date(self):
        if date.today() != self.current_date:
            self.load_medications()

    def clear_cards(self):
        while self.cards.count():
            item = self.cards.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

    def load_medications(self):
        self.current_date = date.today()

        days = [
            "Poniedziałek", "Wtorek", "Środa",
            "Czwartek", "Piątek", "Sobota",
            "Niedziela"
        ]

        self.date_label.setText(
            days[self.current_date.weekday()]
            + ", "
            + self.current_date.strftime("%d.%m.%Y")
        )

        try:
            rows = get_today_medications()

        except sqlite3.Error:
            self.clear_cards()
            self.counter.setText("Błąd odczytu danych")
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
            self.progress.setFormat("Brak danych")

            QMessageBox.critical(
                self,
                "Błąd",
                "Nie udało się odczytać harmonogramu."
            )
            return

        self.clear_cards()

        confirmed = sum(
            row["confirmed_at"] is not None
            and row["cancelled_at"] is None
            for row in rows
        )

        self.counter.setText(
            f"Potwierdzone przyjęcia: "
            f"{confirmed} z {len(rows)}"
        )

        self.progress.setRange(0, max(1, len(rows)))
        self.progress.setValue(confirmed)
        self.progress.setFormat(
            f"{confirmed} / {len(rows)}"
        )

        if not rows:
            empty = QLabel(
                "Brak leków zaplanowanych na dzisiaj."
            )
            empty.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )
            empty.setWordWrap(True)
            self.cards.addWidget(empty)

        for med in rows:
            self.add_card(med)

        self.cards.addStretch()

    def add_card(self, med):
        taken = (
            med["confirmed_at"] is not None
            and med["cancelled_at"] is None
        )

        card = QWidget()
        card.setObjectName("medicationCard")
        card.setStyleSheet("""
            QWidget#medicationCard {
                background-color: white;
                border: 2px solid #b8d0c8;
                border-radius: 10px;
            }

            QWidget#medicationCard QLabel {
                background-color: transparent;
                border: none;
            }
        """)

        contrast = load_preferences()["high_contrast"]

        if contrast:
            card.setStyleSheet("""
                QWidget#medicationCard {
                    background-color: #151515;
                    border: 2px solid white;
                    border-radius: 10px;
                }
                QWidget#medicationCard QLabel {
                    background-color: transparent;
                    color: white;
                    border: none;
                }
            """)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)

        top = QHBoxLayout()

        hour = QLabel(med["scheduled_time"])
        hour.setStyleSheet(
            "font-size: 30px; "
            "font-weight: bold; color: #246b60;"
        )

        status = QLabel(
            "Przyjęto" if taken
            else "Niepotwierdzone"
        )

        status.setStyleSheet(
            "font-weight: bold; color: #246b60;"
            if taken else
            "font-weight: bold; color: #555555;"
        )

        if contrast:
            hour.setStyleSheet(
                "font-size: 30px; font-weight: bold; color: #80e5d5;"
            )
            color = "#90ee90" if taken else "#ffdd66"
            status.setStyleSheet(
                f"font-weight: bold; color: {color};"
            )

        top.addWidget(hour)
        top.addStretch()
        top.addWidget(status)

        layout.addLayout(top)

        name = QLabel(med["name"])
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setWordWrap(True)
        name.setStyleSheet(
            "font-size: 22px; font-weight: bold;"
        )
        layout.addWidget(name)

        strength = (
            med["strength"] + " " +
            med["strength_unit"]
        ).strip()

        details = QLabel(
            ", ".join(
                part for part in
                (strength, med["dosage"])
                if part
            )
        )

        details.setTextFormat(
            Qt.TextFormat.PlainText
        )
        details.setWordWrap(True)
        layout.addWidget(details)

        if taken:
            confirmed_at = datetime.fromisoformat(
                med["confirmed_at"]
            )

            label = QLabel(
                "Potwierdzono o "
                + confirmed_at.strftime("%H:%M")
            )
            layout.addWidget(label)

        button = QPushButton(
            "Cofnij potwierdzenie" if taken
            else "Potwierdź przyjęcie"
        )

        button.setMinimumHeight(55)

        if not taken:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #246b60;
                    color: white;
                    border: 2px solid #246b60;
                    border-radius: 8px;
                }

                QPushButton:hover {
                    background-color: #194d45;
                }

                QPushButton:focus {
                    border: 3px solid #20352f;
                }
            """)

        if contrast:
            button.setStyleSheet("""
                QPushButton {
                    background-color: #151515;
                    color: white;
                    border: 2px solid white;
                    border-radius: 8px;
                }
                QPushButton:hover {
                    background-color: #333333;
                }
                QPushButton:focus {
                    border: 3px solid yellow;
                }
            """)

        button.clicked.connect(
            lambda checked=False,
                   m=med,
                   t=taken,
                   d=self.current_date.isoformat():
            self.change_status(m, t, d)
        )

        layout.addWidget(button)
        self.cards.addWidget(card)

    def change_status(self, med, taken, scheduled_date):

        if not taken:
            try:
                scheduled = datetime.fromisoformat(
                    scheduled_date + "T" +
                    med["scheduled_time"]
                )
            except ValueError:
                QMessageBox.warning(
                    self,
                    "Błąd harmonogramu",
                    "Nieprawidłowa data lub godzina."
                )
                return

            now = datetime.now()

            if now < scheduled:
                warning = QMessageBox(self)
                warning.setWindowTitle(
                    "Wcześniejsze potwierdzenie"
                )
                warning.setIcon(
                    QMessageBox.Icon.Warning
                )
                warning.setTextFormat(
                    Qt.TextFormat.PlainText
                )

                warning.setText(
                    "Planowana godzina przyjęcia leku "
                    "jeszcze nie nastąpiła.\n\n"
                    + "Lek: " + med["name"] + "\n"
                    + "Planowana godzina: "
                    + med["scheduled_time"] + "\n"
                    + "Aktualna godzina: "
                    + now.strftime("%H:%M") + "\n\n"
                    + "Potwierdzaj wyłącznie faktyczne "
                    "przyjęcie leku.\n"
                    + "Nie zmieniaj dawkowania na "
                    "podstawie informacji z programu."
                )

                proceed = warning.addButton(
                    "Kontynuuj",
                    QMessageBox.ButtonRole.AcceptRole
                )

                cancel = warning.addButton(
                    "Anuluj",
                    QMessageBox.ButtonRole.RejectRole
                )

                warning.setDefaultButton(cancel)
                warning.setEscapeButton(cancel)
                warning.exec()

                if warning.clickedButton() != proceed:
                    return

        dialog = QMessageBox(self)
        dialog.setWindowTitle("Potwierdzenie")
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setTextFormat(Qt.TextFormat.PlainText)

        action = (
            "Czy cofnąć potwierdzenie przyjęcia?"
            if taken else
            "Czy potwierdzasz, że lek został przyjęty?"
        )

        dialog.setText(
            action + "\n\n"
            + med["name"] + "\n"
            + "Dawkowanie: " + med["dosage"] + "\n"
            + "Planowana godzina: "
            + med["scheduled_time"]
        )

        yes = dialog.addButton(
            "Tak", QMessageBox.ButtonRole.YesRole
        )

        no = dialog.addButton(
            "Nie", QMessageBox.ButtonRole.NoRole
        )

        dialog.setDefaultButton(no)
        dialog.setEscapeButton(no)
        dialog.exec()

        if dialog.clickedButton() != yes:
            return

        try:
            operation = (
                cancel_intake if taken
                else confirm_intake
            )

            changed = operation(
                med["medication_id"],
                med["scheduled_time"],
                scheduled_date
            )

            if not changed:
                QMessageBox.information(
                    self,
                    "Informacja",
                    "Stan potwierdzenia już się zmienił."
                )

        except (sqlite3.Error, ValueError):
            QMessageBox.warning(
                self,
                "Błąd",
                "Nie udało się zmienić potwierdzenia. "
                "Sprawdź aktualny harmonogram."
            )

        self.load_medications()


    def open_history(self):
        from modules.history_dialog import HistoryDialog

        dialog = HistoryDialog(self)
        dialog.exec()
