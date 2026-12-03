from PySide6.QtCore import QDateTime
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QDateTimeEdit,
    QTextEdit,
    QPushButton,
    QMessageBox
)

from modules.health_repository import (
    MEASUREMENT_UNITS,
    prepare_measurement
)


MEASUREMENT_NAMES = {
    "blood_pressure": "Ciśnienie tętnicze",
    "pulse": "Tętno",
    "glucose": "Glukoza",
    "weight": "Masa ciała",
    "height": "Wzrost",
    "spo2": "Saturacja",
    "temperature": "Temperatura"
}


class HealthMeasurementForm(QDialog):

    def __init__(self, parent=None, measurement=None):
        super().__init__(parent)

        self.values = None

        self.setWindowTitle(
            "Edytuj pomiar" if measurement
            else "Dodaj pomiar zdrowotny"
        )

        self.resize(650, 700)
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

        title = QLabel(self.windowTitle())
        title.setObjectName("title")
        layout.addWidget(title)

        layout.addWidget(QLabel("Rodzaj pomiaru"))

        self.type_input = QComboBox()

        for key, name in MEASUREMENT_NAMES.items():
            self.type_input.addItem(name, key)

        layout.addWidget(self.type_input)

        self.value_label = QLabel("Wartość pomiaru")
        layout.addWidget(self.value_label)

        self.value_input = QLineEdit()
        self.value_input.setMaxLength(20)
        layout.addWidget(self.value_input)

        self.second_label = QLabel(
            "Ciśnienie rozkurczowe"
        )
        layout.addWidget(self.second_label)

        self.second_input = QLineEdit()
        self.second_input.setMaxLength(20)
        layout.addWidget(self.second_input)

        layout.addWidget(QLabel("Jednostka"))

        self.unit_input = QComboBox()
        layout.addWidget(self.unit_input)

        layout.addWidget(
            QLabel("Data i godzina pomiaru")
        )

        self.date_input = QDateTimeEdit(
            QDateTime.currentDateTime()
        )
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat(
            "dd.MM.yyyy HH:mm"
        )

        layout.addWidget(self.date_input)

        layout.addWidget(QLabel("Notatki"))

        self.notes_input = QTextEdit()
        self.notes_input.setAcceptRichText(False)
        self.notes_input.setPlaceholderText(
            "Opcjonalne informacje"
        )
        layout.addWidget(self.notes_input)

        buttons = QHBoxLayout()

        save_button = QPushButton("Zapisz pomiar")
        save_button.clicked.connect(self.save)

        cancel_button = QPushButton("Anuluj")
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(save_button)
        buttons.addWidget(cancel_button)

        layout.addLayout(buttons)

        self.type_input.currentIndexChanged.connect(
            self.change_type
        )

        self.change_type()

        if measurement:
            self.load_measurement(measurement)

    def change_type(self):

        kind = self.type_input.currentData()

        self.unit_input.clear()
        self.unit_input.addItems(
            MEASUREMENT_UNITS[kind]
        )

        pressure = kind == "blood_pressure"

        self.value_label.setText(
            "Ciśnienie skurczowe"
            if pressure else "Wartość pomiaru"
        )

        self.second_label.setVisible(pressure)
        self.second_input.setVisible(pressure)

        self.value_input.clear()
        self.second_input.clear()

    def load_measurement(self, measurement):

        index = self.type_input.findData(
            measurement["measurement_type"]
        )

        self.type_input.setCurrentIndex(index)

        self.value_input.setText(
            str(measurement["value"])
        )

        if measurement["second_value"] is not None:
            self.second_input.setText(
                str(measurement["second_value"])
            )

        self.unit_input.setCurrentText(
            measurement["unit"]
        )

        dt = QDateTime.fromString(
            measurement["measured_at"],
            "yyyy-MM-ddTHH:mm:ss"
        )

        if dt.isValid():
            self.date_input.setDateTime(dt)

        self.notes_input.setPlainText(
            measurement["notes"]
        )

    def save(self):

        try:
            kind = self.type_input.currentData()

            value = float(
                self.value_input.text()
                .strip().replace(",", ".")
            )

            second = None

            if kind == "blood_pressure":
                second = float(
                    self.second_input.text()
                    .strip().replace(",", ".")
                )

            values = {
                "measurement_type": kind,
                "value": value,
                "second_value": second,
                "unit": self.unit_input.currentText(),
                "measured_at":
                    self.date_input.dateTime().toString(
                        "yyyy-MM-ddTHH:mm:ss"
                    ),
                "notes":
                    self.notes_input.toPlainText().strip()
            }

            prepare_measurement(**values)

            self.values = values

        except (ValueError, TypeError) as error:

            QMessageBox.warning(
                self,
                "Nieprawidłowy pomiar",
                "Sprawdź wprowadzone wartości.\n\n"
                + str(error)
            )

            return

        self.accept()

    def get_values(self):
        return self.values
