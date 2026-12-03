from modules.accessibility import accessible_table_style
import sqlite3

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox
)

from modules.health_repository import (
    init_health,
    get_bmi_summary,
    add_measurement,
    get_measurements,
    get_measurement,
    update_measurement,
    delete_measurement
)

from modules.health_measurement_form import (
    HealthMeasurementForm,
    MEASUREMENT_NAMES
)


class HealthMeasurementsDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        init_health()

        self.setWindowTitle("Pomiary zdrowotne")
        self.resize(1200, 700)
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

        title = QLabel("Pomiary zdrowotne")
        title.setObjectName("title")
        layout.addWidget(title)

        bmi_panel = QHBoxLayout()

        self.weight_label = QLabel()
        self.height_label = QLabel()
        self.bmi_label = QLabel()

        for label in (
            self.weight_label,
            self.height_label,
            self.bmi_label
        ):
            label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            label.setMinimumHeight(100)

            label.setStyleSheet("""
                QLabel {
                    background-color: white;
                    border: 2px solid #b8d0c8;
                    border-radius: 10px;
                    padding: 12px;
                    font-size: 20px;
                    font-weight: bold;
                    color: #246b60;
                }
            """)

            bmi_panel.addWidget(label, 1)

        layout.addLayout(bmi_panel)

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Rodzaj pomiaru:"))

        self.filter_input = QComboBox()
        self.filter_input.addItem("Wszystkie", None)

        for key, name in MEASUREMENT_NAMES.items():
            self.filter_input.addItem(name, key)

        filters.addWidget(self.filter_input, 1)
        layout.addLayout(filters)

        self.filter_input.setMinimumHeight(40)

        self.filter_input.setStyleSheet("""
            QComboBox {
                background-color: white;
                border: 2px solid #b8d0c8;
                border-radius: 6px;
                padding: 6px;
                font-size: 18px;
            }
        """)

        self.table = QTableWidget(0, 5)

        self.table.setStyleSheet(accessible_table_style("""
            QTableWidget {
                background-color: white;
                alternate-background-color: #e2efe9;
                gridline-color: #b8d0c8;
                selection-background-color: #246b60;
                selection-color: white;
                font-size: 18px;
            }

            QHeaderView::section {
                background-color: #397b70;
                color: white;
                font-weight: bold;
                padding: 10px;
                border: 1px solid #326b61;
            }

            QTableWidget::item {
                padding: 6px;
            }
        """))


        self.table.setHorizontalHeaderLabels([
            "Data i godzina",
            "Rodzaj pomiaru",
            "Wartość",
            "Jednostka",
            "Notatki"
        ])

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.itemDoubleClicked.connect(
            self.edit_measurement
        )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.info = QLabel()
        layout.addWidget(self.info)

        buttons = QHBoxLayout()

        actions = [
            ("Dodaj", self.add_new_measurement),
            ("Edytuj", self.edit_measurement),
            ("Usuń", self.remove_measurement),
            ("Wykresy", self.open_charts),
            ("Odśwież", self.reload),
            ("Powrót", self.accept)
        ]

        for name, action in actions:
            button = QPushButton(name)
            button.clicked.connect(action)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        self.filter_input.currentIndexChanged.connect(
            self.reload
        )

        self.reload()

    @staticmethod
    def format_number(value):
        return f"{value:g}".replace(".", ",")

    def refresh_bmi(self):

        summary = get_bmi_summary()

        weight = summary["weight"]
        height = summary["height"]
        bmi = summary["bmi"]

        def measurement_text(title, row, unit):

            if row is None:
                return title + "\nBrak pomiaru"

            value = self.format_number(row["value"])

            measured = datetime.fromisoformat(
                row["measured_at"]
            ).strftime("%d.%m.%Y")

            return (
                f"{title}\n"
                f"{value} {unit}\n"
                f"{measured}"
            )

        self.weight_label.setText(
            measurement_text(
                "Masa ciała", weight, "kg"
            )
        )

        self.height_label.setText(
            measurement_text(
                "Wzrost", height, "cm"
            )
        )

        if bmi is None:
            self.bmi_label.setText(
                "Wskaźnik BMI\nBrak danych"
            )
        else:
            value = f"{bmi:.2f}".replace(".", ",")

            self.bmi_label.setText(
                f"Wskaźnik BMI\n{value} kg/m²"
            )

    def open_charts(self):

        from modules.health_charts import HealthChartsDialog

        dialog = HealthChartsDialog(self)

        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def reload(self):

        kind = self.filter_input.currentData()

        try:
            rows = get_measurements(kind)
            self.refresh_bmi()

        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self, "Błąd odczytu", str(error)
            )
            return

        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(rows))

        for index, row in enumerate(rows):

            measured_at = datetime.fromisoformat(
                row["measured_at"]
            ).strftime("%d.%m.%Y %H:%M")

            value = self.format_number(row["value"])

            if row["second_value"] is not None:
                value += "/" + self.format_number(
                    row["second_value"]
                )

            values = [
                measured_at,
                MEASUREMENT_NAMES.get(
                    row["measurement_type"],
                    row["measurement_type"]
                ),
                value,
                row["unit"],
                row["notes"]
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))

                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        row["id"]
                    )

                if column in (0, 2, 3):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.table.setItem(
                    index, column, item
                )

        self.table.resizeRowsToContents()

        self.info.setText(
            f"Wyświetlone pomiary: {len(rows)}"
        )

    def selected_id(self):

        row = self.table.currentRow()

        if row < 0:
            QMessageBox.information(
                self,
                "Pomiary zdrowotne",
                "Zaznacz pomiar na liście."
            )
            return None

        item = self.table.item(row, 0)

        if item is None:
            return None

        return item.data(Qt.ItemDataRole.UserRole)

    def add_new_measurement(self):

        dialog = HealthMeasurementForm(self)

        try:
            if dialog.exec() == QDialog.DialogCode.Accepted:

                values = dialog.get_values()

                add_measurement(**values)

                self.filter_input.setCurrentIndex(0)
                self.reload()

        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self, "Błąd zapisu", str(error)
            )

        finally:
            dialog.deleteLater()

    def edit_measurement(self):

        mid = self.selected_id()

        if mid is None:
            return

        try:
            measurement = get_measurement(mid)

            if measurement is None:
                self.reload()
                return

            dialog = HealthMeasurementForm(
                self, measurement
            )

            try:
                if dialog.exec() == QDialog.DialogCode.Accepted:

                    if update_measurement(
                        mid, **dialog.get_values()
                    ):
                        self.filter_input.setCurrentIndex(0)
                        self.reload()
                    else:
                        QMessageBox.warning(
                            self,
                            "Błąd edycji",
                            "Pomiar już nie istnieje."
                        )
                        self.reload()

            finally:
                dialog.deleteLater()

        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self, "Błąd edycji", str(error)
            )

    def remove_measurement(self):

        mid = self.selected_id()

        if mid is None:
            return

        answer = QMessageBox.question(
            self,
            "Usuń pomiar",
            "Czy na pewno chcesz trwale usunąć "
            "wybrany pomiar?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            delete_measurement(mid)
            self.reload()

        except sqlite3.Error as error:
            QMessageBox.warning(
                self, "Błąd usuwania", str(error)
            )
