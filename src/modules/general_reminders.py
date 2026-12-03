from modules.accessibility import accessible_status_color, load_preferences, accessible_table_style
import sqlite3
from datetime import datetime
from PySide6.QtGui import QColor

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox
)

from modules.general_reminder_form import GeneralReminderForm

from modules.general_reminder_repository import (
    init_general_reminders,
    get_general_reminders,
    get_general_reminder,
    add_general_reminder,
    update_general_reminder,
    delete_general_reminder,
    complete_general_reminder,
    restore_general_reminder
)


class GeneralRemindersDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)

        init_general_reminders()

        self.setWindowTitle(
            "Human Assistant | Przypomnienia"
        )

        self.resize(1250, 650)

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

        heading = QLabel("Przypomnienia")
        heading.setObjectName("title")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        self.table = QTableWidget(0, 6)

        self.table.setHorizontalHeaderLabels([
            "Data",
            "Godzina",
            "Tytuł",
            "Kategoria",
            "Status",
            "Odroczone do"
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

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.table.verticalHeader().setVisible(False)

        self.table.cellDoubleClicked.connect(
            lambda row, column: self.edit_reminder()
        )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.info = QLabel()
        layout.addWidget(self.info)

        buttons = QHBoxLayout()

        actions = [
            ("Dodaj", self.add_reminder),
            ("Edytuj", self.edit_reminder),
            ("Usuń", self.delete_reminder),
            ("Wykonane", self.complete_reminder),
            ("Przywróć", self.restore_reminder)
        ]

        for text, action in actions:
            button = QPushButton(text)
            button.setMinimumHeight(48)
            button.clicked.connect(action)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        bottom = QHBoxLayout()

        refresh = QPushButton("Odśwież")
        refresh.clicked.connect(self.reload)

        back = QPushButton("Powrót")
        back.clicked.connect(self.accept)

        refresh.setMinimumHeight(48)
        back.setMinimumHeight(48)

        bottom.addWidget(refresh)
        bottom.addWidget(back)

        layout.addLayout(bottom)

        manager = getattr(
            parent,
            "general_reminder_manager",
            None
        )

        if manager is not None:
            manager.changed.connect(self.reload)

        self.reload()

    def reload(self):
        rows = get_general_reminders()

        statuses = {
            "pending": "Oczekujące",
            "shown": "Wyświetlone",
            "snoozed": "Odroczone",
            "dismissed": "Zamknięte",
            "completed": "Wykonane"
        }

        self.table.setRowCount(len(rows))

        for index, row in enumerate(rows):

            values = [
                datetime.fromisoformat(
                    row["scheduled_date"]
                ).strftime("%d.%m.%Y"),
                row["scheduled_time"],
                row["title"],
                row["category"],
                statuses.get(row["status"], row["status"]),
                datetime.fromisoformat(
                    row["snoozed_until"]
                ).strftime("%d.%m.%Y %H:%M:%S")
                if row["snoozed_until"] else "" 
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))

                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        row["id"]
                    )

                if column == 4:
                    colors = {
                        "pending": "#946200",
                        "shown": "#246b60",
                        "snoozed": "#205ca8",
                        "dismissed": "#666666",
                        "completed": "#247344"
                    }

                    item.setForeground(
                        QColor(accessible_status_color(colors.get(
                            row["status"], "#20352f"
                        )))
                    )

                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)

                if column in (0, 1, 4, 5):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.table.setItem(index, column, item)

        self.table.resizeRowsToContents()

        active = sum(
            row["active"] == 1 for row in rows
        )

        self.info.setText(
            f"Wszystkie: {len(rows)} | Aktywne: {active}"
        )

    def selected_id(self):
        row = self.table.currentRow()

        if row < 0:
            QMessageBox.information(
                self,
                "Przypomnienia",
                "Najpierw wybierz przypomnienie."
            )
            return None

        return self.table.item(row, 0).data(
            Qt.ItemDataRole.UserRole
        )

    def execute_action(self, action):
        try:
            result = action()

            if not result:
                QMessageBox.information(
                    self,
                    "Przypomnienia",
                    "Nie można wykonać tej operacji."
                )

            self.reload()

        except (sqlite3.Error, ValueError) as error:
            QMessageBox.warning(
                self,
                "Błąd",
                str(error)
            )

    def add_reminder(self):
        dialog = GeneralReminderForm(self)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.execute_action(
                lambda: add_general_reminder(
                    **dialog.get_values()
                )
            )

    def edit_reminder(self):
        reminder_id = self.selected_id()

        if reminder_id is None:
            return

        reminder = get_general_reminder(reminder_id)

        if reminder is None:
            self.reload()
            return

        dialog = GeneralReminderForm(self, reminder)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.execute_action(
                lambda: update_general_reminder(
                    reminder_id,
                    **dialog.get_values()
                )
            )

    def delete_reminder(self):
        reminder_id = self.selected_id()

        if reminder_id is None:
            return

        answer = QMessageBox.question(
            self,
            "Usuwanie przypomnienia",
            "Czy na pewno usunąć przypomnienie?",
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer == QMessageBox.StandardButton.Yes:
            self.execute_action(
                lambda: delete_general_reminder(reminder_id)
            )

    def complete_reminder(self):
        reminder_id = self.selected_id()

        if reminder_id is not None:
            self.execute_action(
                lambda: complete_general_reminder(reminder_id)
            )

    def restore_reminder(self):
        reminder_id = self.selected_id()

        if reminder_id is not None:
            self.execute_action(
                lambda: restore_general_reminder(reminder_id)
            )
