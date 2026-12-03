from PySide6.QtCore import QDate, Qt

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QDateEdit,
    QSpinBox,
    QCheckBox,
    QTextEdit,
    QPushButton,
    QWidget,
    QMessageBox
)

from modules.health_journal_repository import (
    JOURNAL_TYPES,
    validate_entry
)


class HealthJournalForm(QDialog):

    def __init__(self, parent=None, entry=None):
        super().__init__(parent)

        self.setWindowTitle(
            "Edytuj wpis" if entry else "Nowy wpis"
        )

        self.resize(650, 750)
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
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel(
            "Edytuj wpis w dzienniku"
            if entry else "Nowy wpis w dzienniku"
        )

        title.setObjectName("title")
        title.setWordWrap(True)
        layout.addWidget(title)

        layout.addWidget(QLabel("Rodzaj wpisu:"))

        self.kind_input = QComboBox()

        for key, name in JOURNAL_TYPES.items():
            self.kind_input.addItem(name, key)

        layout.addWidget(self.kind_input)

        layout.addWidget(QLabel("Data wpisu:"))

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd.MM.yyyy")
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setMaximumDate(QDate.currentDate())

        layout.addWidget(self.date_input)

        self.rating_label = QLabel("Ocena samopoczucia:")
        layout.addWidget(self.rating_label)

        self.rating_enabled = QCheckBox("Dodaj ocenę")
        self.rating_enabled.setChecked(True)

        layout.addWidget(self.rating_enabled)

        self.rating_input = QSpinBox()
        self.rating_input.setRange(1, 10)
        self.rating_input.setValue(5)
        self.rating_input.setSuffix(" / 10")

        layout.addWidget(self.rating_input)

        self.rating_info = QLabel()
        self.rating_info.setWordWrap(True)
        layout.addWidget(self.rating_info)

        self.duration_panel = QWidget()

        duration_layout = QVBoxLayout(self.duration_panel)
        duration_layout.setContentsMargins(0, 0, 0, 0)

        duration_layout.addWidget(QLabel("Czas trwania snu:"))

        duration_row = QHBoxLayout()

        self.hours_input = QSpinBox()
        self.hours_input.setRange(0, 24)
        self.hours_input.setValue(8)
        self.hours_input.setSuffix(" godz.")

        self.minutes_input = QSpinBox()
        self.minutes_input.setRange(0, 59)
        self.minutes_input.setSuffix(" min")

        duration_row.addWidget(self.hours_input)
        duration_row.addWidget(self.minutes_input)

        duration_layout.addLayout(duration_row)

        layout.addWidget(self.duration_panel)

        self.description_label = QLabel("Notatki:")
        layout.addWidget(self.description_label)

        self.description_input = QTextEdit()
        self.description_input.setAcceptRichText(False)
        self.description_input.setPlaceholderText(
            "Wprowadź własne notatki..."
        )

        layout.addWidget(self.description_input, 1)

        info = QLabel(
            "Dziennik służy do zapisywania własnych "
            "obserwacji i nie zastępuje konsultacji lekarskiej."
        )

        info.setWordWrap(True)
        layout.addWidget(info)

        buttons = QHBoxLayout()

        save = QPushButton("Zapisz")
        cancel = QPushButton("Anuluj")

        save.clicked.connect(self.save_entry)
        cancel.clicked.connect(self.reject)

        buttons.addWidget(save)
        buttons.addWidget(cancel)

        layout.addLayout(buttons)

        self.kind_input.currentIndexChanged.connect(
            self.change_kind
        )

        self.rating_enabled.toggled.connect(
            self.rating_input.setEnabled
        )

        self.hours_input.valueChanged.connect(
            self.change_hours
        )

        self.change_kind()

        if entry:
            self.load_entry(entry)

    def change_hours(self, hours):

        if hours == 24:
            self.minutes_input.setValue(0)
            self.minutes_input.setEnabled(False)
        else:
            self.minutes_input.setEnabled(True)

    def change_kind(self):

        kind = self.kind_input.currentData()

        self.duration_panel.setVisible(kind == "sleep")

        self.rating_enabled.setVisible(
            kind != "wellbeing"
        )

        if kind == "wellbeing":

            self.rating_label.setText(
                "Ocena samopoczucia:"
            )

            self.rating_enabled.setChecked(True)

            self.rating_info.setText(
                "1 = bardzo złe, 10 = bardzo dobre"
            )

            self.description_label.setText("Notatki:")

        elif kind == "sleep":

            self.rating_label.setText("Jakość snu:")

            self.rating_info.setText(
                "1 = bardzo słaba, 10 = bardzo dobra"
            )

            self.description_label.setText("Notatki:")

        else:

            self.rating_label.setText(
                "Nasilenie objawów:"
            )

            self.rating_info.setText(
                "1 = bardzo łagodne, 10 = bardzo silne"
            )

            self.description_label.setText(
                "Opis objawów (obowiązkowy):"
            )

        self.rating_input.setEnabled(
            self.rating_enabled.isChecked()
        )

    def load_entry(self, entry):

        index = self.kind_input.findData(
            entry["entry_type"]
        )

        self.kind_input.setCurrentIndex(index)

        self.date_input.setDate(
            QDate.fromString(
                entry["entry_date"],
                Qt.DateFormat.ISODate
            )
        )

        rating = entry["rating"]

        self.rating_enabled.setChecked(
            rating is not None
        )

        if rating is not None:
            self.rating_input.setValue(rating)

        duration = entry["duration_minutes"]

        if duration is not None:
            hours, minutes = divmod(duration, 60)
            self.hours_input.setValue(hours)
            self.minutes_input.setValue(minutes)

        self.description_input.setPlainText(
            entry["description"]
        )

    def get_values(self):

        kind = self.kind_input.currentData()

        rating = (
            self.rating_input.value()
            if self.rating_enabled.isChecked()
            else None
        )

        duration = None

        if kind == "sleep":

            duration = (
                self.hours_input.value() * 60
                + self.minutes_input.value()
            )

        return {
            "entry_type": kind,
            "entry_date": self.date_input.date().toString(
                Qt.DateFormat.ISODate
            ),
            "rating": rating,
            "duration_minutes": duration,
            "description": (
                self.description_input.toPlainText().strip()
            )
        }

    def save_entry(self):

        try:
            validate_entry(**self.get_values())

        except ValueError as error:

            QMessageBox.warning(
                self,
                "Nieprawidłowe dane",
                str(error)
            )

            return

        self.accept()
