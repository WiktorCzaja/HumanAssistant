from modules.accessibility import accessible_table_style
import sqlite3
from contextlib import closing

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox
)

from modules.database import get_connection
from modules.migration import migrate
from modules.medication_form import MedicationForm
from modules.medication_repository import (
    save_medication, get_schedule
)


DAYS = ["Pon", "Wt", "Śr", "Czw", "Pt", "Sob", "Nd"]


class MedicationsDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        migrate()

        self.setWindowTitle("Human Assistant | Moje leki")
        screen = self.screen().availableGeometry()
        self.resize(min(1100, screen.width() - 40), min(850, screen.height() - 80))
        from modules.window_manager import fit_window
        from PySide6.QtCore import QTimer as FitTimer
        FitTimer.singleShot(0, self, lambda: fit_window(self))
        self.setMinimumSize(320, 240)

        from PySide6.QtWidgets import QScrollArea, QWidget
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)

        title = QLabel("Moje leki")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        info = QLabel("Twój harmonogram przyjmowania leków")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info)

        self.table = QTableWidget(0, 6)

        self.table.setHorizontalHeaderLabels([
            "Nazwa leku",
            "Moc",
            "Dawkowanie",
            "Dni",
            "Godziny",
            "Uwagi"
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

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(60)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(accessible_table_style("""
            QTableWidget {
                font-size: 18px;
                background-color: white;
                alternate-background-color: #edf4f2;
                selection-background-color: #246b60;
                selection-color: white;
            }

            QHeaderView::section {
                background-color: #dceee8;
                color: #20352f;
                padding: 8px;
                font-weight: bold;
            }
        """))
        self.table.setWordWrap(True)

        self.table.cellDoubleClicked.connect(
            lambda row, column: self.edit_medication()
        )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        buttons = QHBoxLayout()

        actions = [
            ("Dodaj lek", self.add_medication),
            ("Edytuj lek", self.edit_medication),
            ("Usuń lek", self.delete_medication)
        ]

        for name, action in actions:
            button = QPushButton(name)
            button.setMinimumHeight(55)
            button.clicked.connect(action)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        today = QPushButton("Dzisiejsze leki")
        today.setMinimumHeight(60)
        today.setStyleSheet("""
            QPushButton {
                background-color: #246b60;
                color: white;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #194d45;
            }
            QPushButton:focus {
                border: 3px solid #20352f;
            }
        """)
        today.clicked.connect(self.open_today)
        layout.addWidget(today)

        self.status = QLabel()
        layout.addWidget(self.status)

        warning = QLabel(
            "Dawkowanie zgodne z zaleceniami lekarza.\n"
            "Przypomnienia działają podczas pracy programu."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)

        back = QPushButton("Powrót do menu głównego")
        back.setMinimumHeight(50)
        back.clicked.connect(self.accept)
        layout.addWidget(back)

        self.load_medications()

    def load_medications(self):
        with closing(get_connection()) as conn:
            rows = conn.execute("""
                SELECT * FROM medications
                WHERE active = 1
                ORDER BY name
            """).fetchall()

        self.table.setRowCount(len(rows))

        for index, med in enumerate(rows):

            schedule = get_schedule(med["id"])

            days = sorted({
                row["weekday"] for row in schedule
            })

            times = sorted({
                row["time"] for row in schedule
            })

            pairs = {
                (row["weekday"], row["time"])
                for row in schedule
            }

            if not schedule:
                day_text = "Do ustalenia"
                time_text = med["time"] + " (stary wpis)"

            elif len(pairs) != len(days) * len(times):
                day_text = "Różne godziny"
                time_text = "; ".join(
                    DAYS[day] + ": " + ", ".join(
                        sorted(
                            hour for d, hour in pairs
                            if d == day
                        )
                    )
                    for day in days
                )

            else:
                day_text = (
                    "Codziennie" if len(days) == 7
                    else ", ".join(DAYS[d] for d in days)
                )
                time_text = ", ".join(times)

            strength = (
                med["strength"] + " " +
                med["strength_unit"]
            ).strip()

            values = [
                med["name"],
                strength,
                med["dosage"],
                day_text,
                time_text,
                med["notes"] or ""
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)

                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        med["id"]
                    )

                self.table.setItem(index, column, item)

        self.table.resizeRowsToContents()

        for row in range(self.table.rowCount()):
            self.table.setRowHeight(
                row, max(60, self.table.rowHeight(row))
            )

        self.status.setText(
            f"Liczba zapisanych leków: {len(rows)}"
        )

    def selected_id(self):
        row = self.table.currentRow()

        if row < 0:
            QMessageBox.information(
                self, "Wybierz lek",
                "Najpierw wybierz lek z listy."
            )
            return None

        return self.table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )

    def save_form(self, form, medication_id=None):
        if form.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            save_medication(form.values(), medication_id)

        except (sqlite3.Error, ValueError):
            QMessageBox.critical(
                self, "Błąd zapisu",
                "Nie udało się zapisać danych. "
                "Sprawdź bazę danych."
            )
            return

        self.load_medications()

    def add_medication(self):
        self.save_form(MedicationForm(self))

    def edit_medication(self):
        medication_id = self.selected_id()

        if medication_id is None:
            return

        with closing(get_connection()) as conn:
            medication = conn.execute("""
                SELECT * FROM medications WHERE id = ?
            """, (medication_id,)).fetchone()

        if medication is None:
            self.load_medications()
            return

        form = MedicationForm(
            self,
            medication,
            get_schedule(medication_id)
        )

        self.save_form(form, medication_id)

    def delete_medication(self):
        medication_id = self.selected_id()

        if medication_id is None:
            return

        dialog = QMessageBox(self)
        dialog.setWindowTitle("Usuwanie leku")
        dialog.setIcon(QMessageBox.Icon.Question)
        dialog.setText(
            "Czy usunąć lek wraz z harmonogramem?"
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
            with closing(get_connection()) as conn:
                with conn:
                    conn.execute("""
                        DELETE FROM medications
                        WHERE id = ?
                    """, (medication_id,))

        except sqlite3.Error:
            QMessageBox.critical(
                self, "Błąd",
                "Nie udało się usunąć leku."
            )
            return

        self.load_medications()


    def open_today(self):
        from modules.today_medications import (
            TodayMedicationsDialog
        )

        dialog = TodayMedicationsDialog(self)
        dialog.exec()
