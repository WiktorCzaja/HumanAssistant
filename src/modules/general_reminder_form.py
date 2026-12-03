from PySide6.QtCore import QDate, QTime
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QDateEdit,
    QTimeEdit,
    QTextEdit,
    QPushButton,
    QMessageBox
)


class GeneralReminderForm(QDialog):

    def __init__(self, parent=None, reminder=None):
        super().__init__(parent)

        self.setWindowTitle(
            "Edytuj przypomnienie"
            if reminder else "Nowe przypomnienie"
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
        layout.setSpacing(12)

        heading = QLabel(self.windowTitle())
        heading.setObjectName("title")
        layout.addWidget(heading)

        layout.addWidget(QLabel("Tytuł"))

        self.title_input = QLineEdit()
        self.title_input.setMaxLength(150)
        layout.addWidget(self.title_input)

        layout.addWidget(QLabel("Kategoria"))

        self.category_input = QComboBox()

        self.category_input.addItems([
            "Wizyta lekarska",
            "Badania",
            "Rehabilitacja",
            "Sprawy urzędowe",
            "Płatności",
            "Sprawy osobiste",
            "Inne"
        ])

        layout.addWidget(self.category_input)

        layout.addWidget(QLabel("Data"))

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd.MM.yyyy")
        self.date_input.setDate(QDate.currentDate())

        layout.addWidget(self.date_input)

        layout.addWidget(QLabel("Godzina"))

        self.time_input = QTimeEdit()
        self.time_input.setDisplayFormat("HH:mm")
        self.time_input.setTime(
            QTime.currentTime().addSecs(300)
        )

        layout.addWidget(self.time_input)

        layout.addWidget(QLabel("Dodatkowy opis"))

        self.description_input = QTextEdit()
        self.description_input.setAcceptRichText(False)
        layout.addWidget(self.description_input)

        buttons = QHBoxLayout()

        save_button = QPushButton("Zapisz")
        cancel_button = QPushButton("Anuluj")

        save_button.setMinimumHeight(48)
        cancel_button.setMinimumHeight(48)

        save_button.clicked.connect(self.validate)
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)

        outer.addLayout(buttons)

        if reminder:
            self.title_input.setText(reminder["title"])

            index = self.category_input.findText(
                reminder["category"]
            )

            if index >= 0:
                self.category_input.setCurrentIndex(index)
            else:
                self.category_input.addItem(
                    reminder["category"]
                )
                self.category_input.setCurrentIndex(
                    self.category_input.count() - 1
                )

            self.date_input.setDate(
                QDate.fromString(
                    reminder["scheduled_date"],
                    "yyyy-MM-dd"
                )
            )

            self.time_input.setTime(
                QTime.fromString(
                    reminder["scheduled_time"],
                    "HH:mm"
                )
            )

            self.description_input.setPlainText(
                reminder["description"]
            )

    def validate(self):
        if not self.title_input.text().strip():
            QMessageBox.warning(
                self,
                "Brak tytułu",
                "Wprowadź tytuł przypomnienia."
            )
            return

        self.accept()

    def get_values(self):
        return {
            "title": self.title_input.text().strip(),
            "description":
                self.description_input.toPlainText().strip(),
            "category": self.category_input.currentText(),
            "scheduled_date":
                self.date_input.date().toString("yyyy-MM-dd"),
            "scheduled_time":
                self.time_input.time().toString("HH:mm")
        }
