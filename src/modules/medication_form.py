from modules.medication_form_style import medication_form_style
from PySide6.QtCore import QTime
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QLineEdit,
    QComboBox, QCheckBox, QPushButton,
    QTimeEdit, QTextEdit, QMessageBox,
    QScrollArea, QWidget
)


class MedicationForm(QDialog):

    def __init__(self, parent=None, medication=None,
                 schedule=None):
        super().__init__(parent)

        self.setWindowTitle(
            "Edytuj lek" if medication else "Dodaj lek"
        )
        self.resize(700, 720)
        from modules.window_manager import fit_window
        from PySide6.QtCore import QTimer as FitTimer
        FitTimer.singleShot(0, self, lambda: fit_window(self))
        self.setMinimumSize(520, 480)

        style = """
            QDialog, QWidget {
                background-color: #edf4f2;
                color: #20352f;
                font-size: 18px;
            }

            QLineEdit, QComboBox, QTimeEdit, QTextEdit {
                background-color: white;
                border: 2px solid #b8d0c8;
                border-radius: 6px;
                padding: 6px;
                min-height: 30px;
                font-size: 18px;
            }

            QCheckBox {
                spacing: 8px;
                min-height: 35px;
            }

            QCheckBox::indicator {
                width: 24px;
                height: 24px;
            }

            QPushButton {
                background-color: white;
                border: 2px solid #b8d0c8;
                border-radius: 8px;
                padding: 8px;
                min-height: 36px;
                font-size: 18px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #dceee8;
            }

            QPushButton#saveButton {
                background-color: #246b60;
                color: white;
            }

            QPushButton#saveButton:hover {
                background-color: #194d45;
            }

            QPushButton:focus,
            QLineEdit:focus,
            QComboBox:focus,
            QTimeEdit:focus,
            QTextEdit:focus {
                border: 3px solid #246b60;
            }

            QScrollBar:vertical {
                width: 22px;
            }
        """
        self.setStyleSheet(medication_form_style(style))

        self.time_rows = []

        outer = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)

        form = QFormLayout()

        self.name = QLineEdit()
        self.name.setMaxLength(150)

        self.strength = QLineEdit()

        self.strength_unit = QComboBox()
        self.strength_unit.addItems([
            "", "mg", "µg", "g", "mg/ml",
            "IU", "%", "inna"
        ])
        self.strength_unit.setEditable(True)

        self.dose_amount = QLineEdit()

        self.dose_unit = QComboBox()
        self.dose_unit.addItems([
            "tabletka", "kapsułka", "ml",
            "kropla", "saszetka", "dawka", "inna"
        ])
        self.dose_unit.setEditable(True)

        strength_layout = QHBoxLayout()
        strength_layout.addWidget(self.strength)
        strength_layout.addWidget(self.strength_unit)

        dose_layout = QHBoxLayout()
        dose_layout.addWidget(self.dose_amount)
        dose_layout.addWidget(self.dose_unit)

        form.addRow("Nazwa leku:", self.name)
        form.addRow("Moc leku:", strength_layout)
        form.addRow("Przepisana ilość:", dose_layout)

        layout.addLayout(form)

        layout.addWidget(QLabel("Dni przyjmowania"))

        self.days = []
        days_layout = QHBoxLayout()

        for name in [
            "Pon", "Wt", "Śr", "Czw",
            "Pt", "Sob", "Nd"
        ]:
            checkbox = QCheckBox(name)
            self.days.append(checkbox)
            days_layout.addWidget(checkbox)

        layout.addLayout(days_layout)

        daily = QPushButton("Codziennie")
        daily.clicked.connect(self.select_all_days)
        layout.addWidget(daily)

        layout.addWidget(QLabel("Godziny przyjmowania"))

        self.times_layout = QVBoxLayout()
        layout.addLayout(self.times_layout)

        add_time = QPushButton("Dodaj godzinę")
        add_time.clicked.connect(
            lambda: self.add_time("12:00")
        )
        layout.addWidget(add_time)

        self.reminder = QCheckBox(
            "Włącz przypomnienia o przyjęciu leku"
        )
        layout.addWidget(self.reminder)

        notice = QLabel(
            "Przypomnienia działają podczas pracy programu."
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)

        layout.addWidget(QLabel("Zalecenia lekarza i uwagi"))

        self.notes = QTextEdit()
        self.notes.setMinimumHeight(80)
        self.notes.setMaximumHeight(120)
        layout.addWidget(self.notes)

        warning = QLabel(
            "Wprowadzaj wyłącznie dawkowanie "
            "zgodne z zaleceniami lekarza."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        scroll.setWidget(content)
        outer.addWidget(scroll)

        buttons = QHBoxLayout()

        save = QPushButton("Zapisz")
        save.setObjectName("saveButton")
        cancel = QPushButton("Anuluj")

        save.clicked.connect(self.validate_form)
        cancel.clicked.connect(self.reject)

        buttons.addWidget(save)
        buttons.addWidget(cancel)
        outer.addLayout(buttons)

        if medication is not None:
            self.name.setText(medication["name"])
            self.strength.setText(medication["strength"])
            self.strength_unit.setCurrentText(
                medication["strength_unit"]
            )
            self.dose_amount.setText(
                medication["dose_amount"]
            )
            self.dose_unit.setCurrentText(
                medication["dose_unit"]
            )
            self.notes.setPlainText(
                medication["notes"] or ""
            )
            self.reminder.setChecked(
                bool(medication["reminder"])
            )

            if not medication["dose_amount"]:
                self.dose_amount.setPlaceholderText(
                    medication["dosage"]
                )

            if schedule:
                pairs = {
                    (row["weekday"], row["time"])
                    for row in schedule
                }

                days = {day for day, hour in pairs}
                hours = {hour for day, hour in pairs}

                if len(pairs) != len(days) * len(hours):
                    self.unsupported_schedule = True
                else:
                    self.unsupported_schedule = False

                for day in days:
                    self.days[day].setChecked(True)

                for hour in sorted(hours):
                    self.add_time(hour)
            else:
                self.add_time(medication["time"])
        else:
            self.add_time("08:00")

    def select_all_days(self):
        for checkbox in self.days:
            checkbox.setChecked(True)

    def add_time(self, value="08:00"):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)

        editor = QTimeEdit()
        editor.setDisplayFormat("HH:mm")
        editor.setTime(QTime.fromString(value, "HH:mm"))

        remove = QPushButton("Usuń")
        remove.clicked.connect(
            lambda: self.remove_time(row)
        )

        layout.addWidget(editor)
        layout.addWidget(remove)

        self.time_rows.append((row, editor))
        self.times_layout.addWidget(row)

    def remove_time(self, row):
        if len(self.time_rows) <= 1:
            return

        self.time_rows = [
            item for item in self.time_rows
            if item[0] is not row
        ]

        self.times_layout.removeWidget(row)
        row.deleteLater()

    def selected_days(self):
        return [
            index for index, checkbox
            in enumerate(self.days)
            if checkbox.isChecked()
        ]

    def selected_times(self):
        return sorted({
            editor.time().toString("HH:mm")
            for row, editor in self.time_rows
        })

    def validate_form(self):
        if getattr(self, "unsupported_schedule", False):
            QMessageBox.warning(
                self, "Harmonogram",
                "Ten harmonogram wymaga innego "
                "formularza edycji."
            )
            return

        checks = [
            (self.name.text().strip(),
             "Wprowadź nazwę leku."),
            (self.dose_amount.text().strip(),
             "Wprowadź przepisaną ilość."),
            (self.dose_unit.currentText().strip(),
             "Wprowadź jednostkę dawkowania."),
            (self.selected_days(),
             "Wybierz dni przyjmowania."),
            (self.selected_times(),
             "Wybierz godzinę przyjmowania.")
        ]

        for valid, message in checks:
            if not valid:
                QMessageBox.warning(
                    self, "Brak danych", message
                )
                return

        if self.strength.text().strip() and not \
                self.strength_unit.currentText().strip():
            QMessageBox.warning(
                self, "Brak danych",
                "Wprowadź jednostkę mocy leku."
            )
            return

        self.accept()

    def values(self):
        return {
            "name": self.name.text().strip(),
            "strength": self.strength.text().strip(),
            "strength_unit":
                self.strength_unit.currentText().strip(),
            "dose_amount": self.dose_amount.text().strip(),
            "dose_unit":
                self.dose_unit.currentText().strip(),
            "notes": self.notes.toPlainText().strip(),
            "reminder": int(self.reminder.isChecked()),
            "days": self.selected_days(),
            "times": self.selected_times()
        }
