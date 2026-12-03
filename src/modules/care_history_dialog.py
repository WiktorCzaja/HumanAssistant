from datetime import datetime

from PySide6.QtCore import Qt, QDate

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QGridLayout,
    QLabel, QPushButton, QComboBox,
    QDateEdit, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView
)

from modules.care_history import CARE_HISTORY_STATUSES
from modules.care_history_repository import get_history
from modules.care_profile_repository import get_profile
from modules.care_task_repository import get_tasks
from modules.care_report_repository import calculate_statistics
from modules.care_history_form import CareHistoryForm
from modules.care_reports import CareReportsDialog


class CareHistoryDialog(QDialog):

    def __init__(self, session, profile_id, parent=None):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.entries = []
        self.profile_active = False
        self.has_tasks = False
        self._cleaned_up = False
        self._loaded = False

        self.setWindowTitle("Historia opieki")
        self.resize(1250, 850)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        QTimer.singleShot(0, self, lambda: fit_window(self))

        title = QLabel("Historia opieki")
        title.setObjectName("title")
        layout.addWidget(title)

        self.profile_label = QLabel()
        self.profile_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        layout.addWidget(self.profile_label)

        filters = QGridLayout()

        today = QDate.currentDate()

        self.start_input = QDateEdit(today.addDays(-30))
        self.end_input = QDateEdit(today)

        for widget in (self.start_input, self.end_input):
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("dd.MM.yyyy")

        self.date_basis = QComboBox()
        self.date_basis.addItem("Według terminu", "scheduled")
        self.date_basis.addItem("Według daty zapisu", "recorded")

        self.task_filter = QComboBox()
        self.task_filter.addItem("Wszystkie", None)

        self.status_filter = QComboBox()
        self.status_filter.addItem("Wszystkie", None)

        for value, label in CARE_HISTORY_STATUSES.items():
            self.status_filter.addItem(label, value)

        filters.addWidget(QLabel("Data od:"), 0, 0)
        filters.addWidget(self.start_input, 0, 1)

        filters.addWidget(QLabel("Data do:"), 0, 2)
        filters.addWidget(self.end_input, 0, 3)

        filters.addWidget(QLabel("Czynność:"), 1, 0)
        filters.addWidget(self.task_filter, 1, 1)

        filters.addWidget(QLabel("Status:"), 1, 2)
        filters.addWidget(self.status_filter, 1, 3)

        filters.addWidget(QLabel("Rodzaj daty:"), 2, 0)
        filters.addWidget(self.date_basis, 2, 1, 1, 3)

        layout.addLayout(filters)

        self.table = QTableWidget(0, 5)

        self.table.setHorizontalHeaderLabels([
            "Termin",
            "Data zapisu",
            "Czynność",
            "Czas",
            "Status"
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

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        statistics = QGridLayout()

        self.stat_labels = {}

        stat_names = {
            "total": "Wszystkie wpisy",
            "completed": "Wykonane",
            "partial": "Częściowo wykonane",
            "skipped": "Pominięte",
            "not_completed": "Niewykonane",
            "duration_minutes": "Łączny czas"
        }

        for index, (key, name) in enumerate(
            stat_names.items()
        ):

            label = QLabel(name + ": 0")
            self.stat_labels[key] = (label, name)

            statistics.addWidget(
                label, index // 2, index % 2
            )

        layout.addLayout(statistics)

        controls = QGridLayout()

        self.add_button = QPushButton("Dodaj wpis ręcznie")
        self.edit_button = QPushButton("Edytuj wpis")
        self.details_button = QPushButton("Szczegóły wpisu")
        self.report_button = QPushButton("Raport opieki")
        self.refresh_button = QPushButton("Odśwież")
        self.back_button = QPushButton("Powrót")

        buttons = [
            self.add_button,
            self.edit_button,
            self.details_button,
            self.report_button,
            self.refresh_button,
            self.back_button
        ]

        for index, button in enumerate(buttons):

            button.setMinimumHeight(55)

            controls.addWidget(
                button, index // 2, index % 2
            )

        layout.addLayout(controls)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.start_input.dateChanged.connect(
            self.reload_history
        )

        self.end_input.dateChanged.connect(
            self.reload_history
        )

        self.task_filter.currentIndexChanged.connect(
            self.reload_history
        )

        self.status_filter.currentIndexChanged.connect(
            self.reload_history
        )

        self.date_basis.currentIndexChanged.connect(
            self.reload_history
        )

        self.table.itemSelectionChanged.connect(
            self.update_buttons
        )

        self.add_button.clicked.connect(
            lambda: self.open_form("add")
        )

        self.edit_button.clicked.connect(
            lambda: self.open_form("edit")
        )

        self.details_button.clicked.connect(
            lambda: self.open_form("details")
        )

        self.report_button.clicked.connect(
            self.open_report
        )

        self.refresh_button.clicked.connect(
            self.reload_history
        )

        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.load_profile()

    def load_profile(self):

        if self._cleaned_up:
            return

        try:

            key = self.session.get_master_key()

            profile = get_profile(self.profile_id, key)

            if profile is None:
                raise ValueError()

            tasks = get_tasks(
                self.profile_id,
                key,
                include_inactive=True
            )

            self.session.get_master_key()

            self.profile_active = profile["active"]

            self.has_tasks = any(
                task["active"] for task in tasks
            )

            self.profile_label.setText(
                "Podopieczny: " + profile["name"]
            )

            previous = self.task_filter.currentData()

            self.task_filter.blockSignals(True)

            try:

                self.task_filter.clear()
                self.task_filter.addItem("Wszystkie", None)

                for task in tasks:

                    name = task["name"]

                    if not task["active"]:
                        name += " (archiwalna)"

                    self.task_filter.addItem(
                        name, task["id"]
                    )

                index = self.task_filter.findData(previous)

                self.task_filter.setCurrentIndex(
                    max(0, index)
                )

            finally:
                self.task_filter.blockSignals(False)

            self._loaded = True
            self.reload_history()

        except Exception:

            self.clear_data()

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się odczytać profilu."
                )

            self.update_buttons()

    def format_date(self, value):

        if not value:
            return "Nie określono"

        return datetime.fromisoformat(value).strftime(
            "%d.%m.%Y %H:%M"
        )

    def reload_history(self, *args):

        if self._cleaned_up or not self._loaded:
            return

        self.clear_history()

        try:

            key = self.session.get_master_key()

            start = self.start_input.date().toPython()
            end = self.end_input.date().toPython()

            if end < start:

                self.status_label.setText(
                    "Nieprawidłowy zakres dat."
                )

                self.update_buttons()
                return

            entries = get_history(
                self.profile_id,
                key,
                start_date=start,
                end_date=end,
                task_id=self.task_filter.currentData(),
                status=self.status_filter.currentData(),
                date_basis=self.date_basis.currentData()
            )

            self.session.get_master_key()

            self.entries = entries

            self.table.setRowCount(len(entries))

            for row, entry in enumerate(entries):

                values = [
                    self.format_date(entry["scheduled_at"]),
                    self.format_date(entry["recorded_at"]),
                    entry["task_name"],
                    str(entry["duration_minutes"]) + " min"
                    if entry["duration_minutes"]
                    else "Nie określono",
                    CARE_HISTORY_STATUSES[entry["status"]]
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(value)

                    if column == 0:
                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            entry["id"]
                        )

                    self.table.setItem(row, column, item)

            stats = calculate_statistics(entries)

            for key, (label, name) in self.stat_labels.items():

                value = str(stats[key])

                if key == "duration_minutes":
                    value += " min"

                label.setText(name + ": " + value)

            self.status_label.setText(
                "Liczba wpisów: " + str(len(entries))
                if entries else
                "Brak wpisów dla wybranych filtrów."
            )

        except Exception:

            self.clear_history()

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się odczytać historii."
                )

        self.update_buttons()

    def selected_entry(self):

        if not self.session.is_unlocked():
            return None

        rows = self.table.selectionModel().selectedRows(0)

        if not rows:
            return None

        item = self.table.item(rows[0].row(), 0)

        if item is None:
            return None

        entry_id = item.data(Qt.ItemDataRole.UserRole)

        return next(
            (
                entry for entry in self.entries
                if entry["id"] == entry_id
            ),
            None
        )

    def update_buttons(self, *args):

        unlocked = (
            not self._cleaned_up
            and self.session.is_unlocked()
        )

        ready = unlocked and self._loaded

        selected = self.selected_entry() if ready else None

        self.add_button.setEnabled(
            ready and self.profile_active and self.has_tasks
        )

        self.edit_button.setEnabled(
            ready and self.profile_active
            and selected is not None
        )

        self.details_button.setEnabled(
            ready and selected is not None
        )

        self.report_button.setEnabled(ready)
        self.refresh_button.setEnabled(ready)

        for widget in (
            self.start_input,
            self.end_input,
            self.task_filter,
            self.status_filter,
            self.date_basis
        ):
            widget.setEnabled(ready)

    def open_form(self, mode):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        buttons = {
            "add": self.add_button,
            "edit": self.edit_button,
            "details": self.details_button
        }

        if not buttons[mode].isEnabled():
            return

        entry = self.selected_entry()

        if mode != "add" and entry is None:
            return

        dialog = CareHistoryForm(
            self.session,
            self.profile_id,
            history_id=(
                None if mode == "add" else entry["id"]
            ),
            readonly=(mode == "details"),
            parent=self
        )

        try:

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()

        if self.session.is_unlocked():
            self.load_profile()

    def open_report(self):

        self.session.check_timeout()

        if (
            not self.session.is_unlocked()
            or not self.report_button.isEnabled()
        ):
            return

        dialog = CareReportsDialog(
            self.session,
            self.profile_id,
            parent=self
        )

        try:

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()

    def clear_history(self):

        self.entries.clear()
        self.table.clearContents()
        self.table.setRowCount(0)

        for label, name in self.stat_labels.values():
            label.setText(name + ": 0")

        self.status_label.clear()

    def clear_data(self):

        self._loaded = False
        self.profile_active = False
        self.has_tasks = False

        self.clear_history()
        self.profile_label.clear()

        self.task_filter.blockSignals(True)

        try:
            self.task_filter.clear()
        finally:
            self.task_filter.blockSignals(False)

    def on_locked(self, reason):

        self.clear_data()
        self.update_buttons()
        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True

        self.clear_data()
        self.update_buttons()

        self.profile_id = None

        self.session.locked.disconnect(self.on_locked)
