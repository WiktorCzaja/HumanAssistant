from modules.accessibility import accessible_table_style
import sqlite3

from datetime import date, timedelta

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

from modules.health_repository import init_health

from modules.health_journal_repository import (
    JOURNAL_TYPES,
    add_journal_entry,
    get_journal_entries,
    get_journal_entry,
    update_journal_entry,
    delete_journal_entry
)

from modules.health_journal_form import HealthJournalForm


class HealthJournalDialog(QDialog):

    def __init__(self, parent=None):

        super().__init__(parent)

        init_health()

        self.setWindowTitle("Dziennik zdrowia")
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

        title = QLabel("Dziennik zdrowia")
        title.setObjectName("title")
        layout.addWidget(title)

        filters = QHBoxLayout()

        filters.addWidget(QLabel("Rodzaj wpisu:"))

        self.kind_input = QComboBox()
        self.kind_input.addItem("Wszystkie", None)

        for key, name in JOURNAL_TYPES.items():
            self.kind_input.addItem(name, key)

        filters.addWidget(self.kind_input, 1)

        filters.addWidget(QLabel("Zakres:"))

        self.range_input = QComboBox()

        self.range_input.addItem("Ostatnie 7 dni", 7)
        self.range_input.addItem("Ostatnie 30 dni", 30)
        self.range_input.addItem("Ostatnie 90 dni", 90)
        self.range_input.addItem("Wszystkie wpisy", None)

        self.range_input.setCurrentIndex(1)

        filters.addWidget(self.range_input, 1)

        for combo in (self.kind_input, self.range_input):

            combo.setMinimumHeight(40)

            combo.setStyleSheet("""
                QComboBox {
                    background-color: white;
                    border: 2px solid #b8d0c8;
                    border-radius: 6px;
                    padding: 6px;
                    font-size: 18px;
                }
            """)

        layout.addLayout(filters)

        self.table = QTableWidget(0, 5)

        self.table.setHorizontalHeaderLabels([
            "Data",
            "Kategoria",
            "Ocena",
            "Czas snu",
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
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            4, QHeaderView.ResizeMode.Stretch
        )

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

        self.table.itemDoubleClicked.connect(
            self.edit_entry
        )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.info = QLabel()
        layout.addWidget(self.info)

        buttons = QHBoxLayout()

        actions = [
            ("Dodaj", self.add_entry),
            ("Edytuj", self.edit_entry),
            ("Usuń", self.remove_entry),
            ("Odśwież", self.reload),
            ("Powrót", self.accept)
        ]

        for name, action in actions:

            button = QPushButton(name)
            button.clicked.connect(action)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        self.kind_input.currentIndexChanged.connect(
            self.reload
        )

        self.range_input.currentIndexChanged.connect(
            self.reload
        )

        self.reload()

    def reload(self):

        kind = self.kind_input.currentData()
        days = self.range_input.currentData()

        start_date = None
        end_date = None

        if days is not None:

            today = date.today()

            start_date = (
                today - timedelta(days=days - 1)
            ).isoformat()

            end_date = today.isoformat()

        try:

            rows = get_journal_entries(
                entry_type=kind,
                start_date=start_date,
                end_date=end_date
            )

        except (sqlite3.Error, ValueError) as error:

            QMessageBox.warning(
                self, "Błąd odczytu", str(error)
            )

            return

        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.setRowCount(len(rows))

        for index, row in enumerate(rows):

            entry_date = date.fromisoformat(
                row["entry_date"]
            ).strftime("%d.%m.%Y")

            rating = (
                f'{row["rating"]}/10'
                if row["rating"] is not None
                else "Brak oceny"
            )

            duration = "Nie dotyczy"

            if row["duration_minutes"] is not None:

                hours, minutes = divmod(
                    row["duration_minutes"], 60
                )

                duration = f"{hours} godz. {minutes} min"

            values = [
                entry_date,
                JOURNAL_TYPES.get(
                    row["entry_type"],
                    row["entry_type"]
                ),
                rating,
                duration,
                row["description"]
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))

                if column == 0:

                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        row["id"]
                    )

                if column in (0, 1, 2, 3):

                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.table.setItem(index, column, item)

        self.table.resizeRowsToContents()

        self.info.setText(
            f"Wyświetlone wpisy: {len(rows)}"
        )

    def selected_id(self):

        row = self.table.currentRow()

        if row < 0:

            QMessageBox.information(
                self,
                "Dziennik zdrowia",
                "Zaznacz wpis na liście."
            )

            return None

        item = self.table.item(row, 0)

        if item is None:
            return None

        return item.data(Qt.ItemDataRole.UserRole)

    def add_entry(self):

        dialog = HealthJournalForm(self)

        try:

            if dialog.exec() == QDialog.DialogCode.Accepted:

                add_journal_entry(
                    **dialog.get_values()
                )

                self.kind_input.setCurrentIndex(0)
                self.range_input.setCurrentIndex(3)
                self.reload()

        except (sqlite3.Error, ValueError) as error:

            QMessageBox.warning(
                self, "Błąd zapisu", str(error)
            )

        finally:
            dialog.deleteLater()

    def edit_entry(self):

        entry_id = self.selected_id()

        if entry_id is None:
            return

        try:

            entry = get_journal_entry(entry_id)

            if entry is None:
                self.reload()
                return

            dialog = HealthJournalForm(self, entry)

            try:

                if dialog.exec() == QDialog.DialogCode.Accepted:

                    if update_journal_entry(
                        entry_id,
                        **dialog.get_values()
                    ):

                        self.kind_input.setCurrentIndex(0)
                        self.range_input.setCurrentIndex(3)

                    else:

                        QMessageBox.warning(
                            self,
                            "Błąd edycji",
                            "Wpis już nie istnieje."
                        )

                    self.reload()

            finally:
                dialog.deleteLater()

        except (sqlite3.Error, ValueError) as error:

            QMessageBox.warning(
                self, "Błąd edycji", str(error)
            )

    def remove_entry(self):

        entry_id = self.selected_id()

        if entry_id is None:
            return

        message = QMessageBox(self)

        message.setIcon(QMessageBox.Icon.Question)
        message.setWindowTitle("Usuń wpis")

        message.setText(
            "Czy na pewno chcesz trwale usunąć wybrany wpis?"
        )

        yes = message.addButton(
            "Tak", QMessageBox.ButtonRole.YesRole
        )

        no = message.addButton(
            "Nie", QMessageBox.ButtonRole.NoRole
        )

        message.setDefaultButton(no)
        message.setEscapeButton(no)

        message.exec()

        if message.clickedButton() != yes:
            return

        try:

            delete_journal_entry(entry_id)
            self.reload()

        except sqlite3.Error as error:

            QMessageBox.warning(
                self, "Błąd usuwania", str(error)
            )
