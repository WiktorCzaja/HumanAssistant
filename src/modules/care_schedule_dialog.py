from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView,
    QProgressBar, QMessageBox
)

from modules.care_schedule import CARE_WEEKDAYS
from modules.care_task import CARE_TASK_CATEGORIES
from modules.care_history import CARE_HISTORY_STATUSES

from modules.care_profile_repository import get_profile
from modules.care_schedule_repository import (
    get_daily_schedule,
    set_schedule_active
)
from modules.care_history_repository import get_history

from modules.care_schedule_form import CareScheduleForm
from modules.care_occurrence_form import CareOccurrenceForm
from modules.care_history_dialog import CareHistoryDialog


class CareScheduleDialog(QDialog):

    def __init__(self, session, profile_id, parent=None):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.day = date.today()
        self.entries = []
        self._cleaned_up = False

        self.setWindowTitle("Harmonogram opieki")
        self.resize(1150, 800)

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

        title = QLabel("Harmonogram opieki")
        title.setObjectName("title")
        layout.addWidget(title)

        self.profile_label = QLabel()
        layout.addWidget(self.profile_label)

        navigation = QHBoxLayout()

        self.previous_button = QPushButton("Poprzedni tydzień")
        self.today_button = QPushButton("Dzisiaj")
        self.next_button = QPushButton("Następny tydzień")

        navigation.addWidget(self.previous_button)
        navigation.addWidget(self.today_button)
        navigation.addWidget(self.next_button)

        layout.addLayout(navigation)

        self.week_label = QLabel()
        self.week_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        layout.addWidget(self.week_label)

        week_layout = QHBoxLayout()
        self.day_buttons = []

        for index in range(7):

            button = QPushButton()
            button.setCheckable(True)
            button.setMinimumHeight(65)

            button.clicked.connect(
                lambda checked=False, i=index:
                self.select_weekday(i)
            )

            self.day_buttons.append(button)
            week_layout.addWidget(button)

        layout.addLayout(week_layout)

        self.date_label = QLabel()
        layout.addWidget(self.date_label)

        self.table = QTableWidget(0, 4)

        self.table.setHorizontalHeaderLabels([
            "Godzina",
            "Czynność",
            "Kategoria",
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
            1, QHeaderView.ResizeMode.Stretch
        )

        for column in (0, 2, 3):

            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.progress_label = QLabel()
        layout.addWidget(self.progress_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)

        layout.addWidget(self.progress)

        controls = QGridLayout()

        self.buttons = {}

        actions = [
            ("add", "Dodaj do harmonogramu"),
            ("edit", "Edytuj termin"),
            ("record", "Zapisz wykonanie"),
            ("archive", "Archiwizuj termin"),
            ("history", "Historia opieki"),
            ("back", "Powrót")
        ]

        for index, (name, label) in enumerate(actions):

            button = QPushButton(label)
            button.setMinimumHeight(55)

            self.buttons[name] = button

            controls.addWidget(
                button, index // 2, index % 2
            )

        layout.addLayout(controls)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        self.previous_button.clicked.connect(
            lambda: self.change_week(-7)
        )

        self.next_button.clicked.connect(
            lambda: self.change_week(7)
        )

        self.today_button.clicked.connect(self.go_today)

        self.buttons["add"].clicked.connect(
            lambda: self.open_form(False)
        )

        self.buttons["edit"].clicked.connect(
            lambda: self.open_form(True)
        )

        self.buttons["record"].clicked.connect(
            self.open_occurrence
        )

        self.buttons["archive"].clicked.connect(
            self.archive_schedule
        )

        self.buttons["history"].clicked.connect(
            self.open_history
        )

        self.buttons["back"].clicked.connect(self.reject)

        self.table.itemSelectionChanged.connect(
            self.update_buttons
        )

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.reload()

    def week_start(self):

        return self.day - timedelta(
            days=self.day.weekday()
        )

    def change_week(self, offset):

        if not self.session.is_unlocked():
            return

        self.day += timedelta(days=offset)
        self.reload()

    def go_today(self):

        self.day = date.today()
        self.reload()

    def select_weekday(self, index):

        self.day = self.week_start() + timedelta(
            days=index
        )

        self.reload()

    def update_calendar(self):

        start = self.week_start()
        end = start + timedelta(days=6)

        self.week_label.setText(
            start.strftime("%d.%m.%Y")
            + " – "
            + end.strftime("%d.%m.%Y")
        )

        for index, button in enumerate(self.day_buttons):

            current = start + timedelta(days=index)

            button.setText(
                CARE_WEEKDAYS[index][:3]
                + "\n"
                + current.strftime("%d.%m")
            )

            button.setChecked(current == self.day)

        self.date_label.setText(
            CARE_WEEKDAYS[self.day.weekday()]
            + ", "
            + self.day.strftime("%d.%m.%Y")
        )

    def reload(self):

        if self._cleaned_up:
            return

        self.clear_data()

        try:

            key = self.session.get_master_key()

            profile = get_profile(self.profile_id, key)

            if not profile or not profile["active"]:
                raise ValueError()

            entries = get_daily_schedule(
                self.profile_id, key, self.day
            )

            history = get_history(
                self.profile_id,
                key,
                start_date=self.day,
                end_date=self.day,
                date_basis="scheduled"
            )

            recorded = {
                (
                    item.get("schedule_id"),
                    item["scheduled_at"]
                ): item
                for item in history
                if item.get("schedule_id")
            }

            self.session.get_master_key()

            self.profile_label.setText(
                "Podopieczny: " + profile["name"]
            )

            self.update_calendar()

            completed = 0

            for entry in entries:

                scheduled_at = (
                    self.day.isoformat()
                    + "T"
                    + entry["scheduled_time"]
                    + ":00"
                )

                previous = recorded.get(
                    (entry["id"], scheduled_at)
                )

                entry["history"] = previous

                if previous:

                    status = CARE_HISTORY_STATUSES[
                        previous["status"]
                    ]

                    if previous["status"] == "completed":
                        completed += 1

                else:

                    status = "Oczekuje"

                row = self.table.rowCount()
                self.table.insertRow(row)

                values = [
                    entry["scheduled_time"],
                    entry["task_name"],
                    CARE_TASK_CATEGORIES[
                        entry["task_category"]
                    ],
                    status
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(value)

                    if column == 0:

                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            entry["id"]
                        )

                    self.table.setItem(row, column, item)

            self.entries = entries

            total = len(entries)

            self.progress_label.setText(
                f"Wykonano {completed} z {total} czynności"
            )

            self.progress.setValue(
                round(completed * 100 / total)
                if total else 0
            )

            self.status_label.setText(
                f"Zaplanowane czynności: {total}"
                if total else
                "Brak czynności w wybranym dniu."
            )

            self.buttons["add"].setEnabled(True)

        except Exception:

            self.clear_data()

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się odczytać harmonogramu."
                )

        self.update_buttons()

    def selected_entry(self):

        if not self.session.is_unlocked():
            return None

        rows = self.table.selectionModel().selectedRows(0)

        if len(rows) != 1:
            return None

        item = self.table.item(rows[0].row(), 0)

        if item is None:
            return None

        schedule_id = item.data(
            Qt.ItemDataRole.UserRole
        )

        return next(
            (
                entry for entry in self.entries
                if entry["id"] == schedule_id
            ),
            None
        )

    def update_buttons(self):

        unlocked = (
            not self._cleaned_up
            and self.session.is_unlocked()
        )

        entry = self.selected_entry() if unlocked else None

        self.buttons["edit"].setEnabled(
            unlocked and entry is not None
        )

        can_record = False

        if unlocked and entry is not None:

            scheduled = datetime.fromisoformat(
                self.day.isoformat()
                + "T"
                + entry["scheduled_time"]
            )

            can_record = (
                entry.get("history") is not None
                or scheduled <= datetime.now()
            )

        self.buttons["record"].setEnabled(can_record)

        self.buttons["record"].setText(
            "Edytuj wykonanie"
            if entry and entry.get("history")
            else "Zapisz wykonanie"
        )

        self.buttons["archive"].setEnabled(
            unlocked and entry is not None
        )

        self.buttons["history"].setEnabled(
            unlocked and self.buttons["add"].isEnabled()
        )

        if not unlocked:
            self.buttons["add"].setEnabled(False)

        for button in (
            self.previous_button,
            self.today_button,
            self.next_button,
            *self.day_buttons
        ):

            button.setEnabled(unlocked)

    def open_form(self, editing):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        if not self.buttons["add"].isEnabled():
            return

        schedule_id = None

        if editing:

            entry = self.selected_entry()

            if entry is None:
                return

            schedule_id = entry["id"]

        dialog = CareScheduleForm(
            self.session,
            self.profile_id,
            schedule_id=schedule_id,
            day=self.day,
            parent=self
        )

        try:

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()

        if self.session.is_unlocked():
            self.reload()

    def open_occurrence(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        if not self.buttons["record"].isEnabled():
            return

        entry = self.selected_entry()

        if entry is None:
            return

        dialog = CareOccurrenceForm(
            self.session,
            self.profile_id,
            entry,
            self.day,
            parent=self
        )

        try:

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()

        if self.session.is_unlocked():
            self.reload()

    def open_history(self):

        self.session.check_timeout()

        if (
            not self.session.is_unlocked()
            or not self.buttons["history"].isEnabled()
        ):
            return

        dialog = CareHistoryDialog(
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

        if self.session.is_unlocked():
            self.reload()

    def archive_schedule(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        entry = self.selected_entry()

        if entry is None:
            return

        schedule_id = entry["id"]

        confirmation = QMessageBox(self)

        confirmation.setWindowTitle(
            "Archiwizacja terminu"
        )

        confirmation.setText(
            "Czy przenieść termin do archiwum? "
            "Przyszłe przypomnienia zostaną wyłączone. "
            "Dotychczasowa historia zostanie zachowana."
        )

        yes = confirmation.addButton(
            "Tak",
            QMessageBox.ButtonRole.YesRole
        )

        no = confirmation.addButton(
            "Nie",
            QMessageBox.ButtonRole.NoRole
        )

        confirmation.setDefaultButton(no)
        confirmation.setEscapeButton(no)

        def reject_confirmation(reason):
            confirmation.reject()

        self.session.locked.connect(
            reject_confirmation
        )

        try:

            confirmation.exec()

            accepted = (
                confirmation.clickedButton() == yes
            )

        finally:

            self.session.locked.disconnect(
                reject_confirmation
            )

            confirmation.deleteLater()

        if not accepted:
            return

        try:

            key = self.session.get_master_key()

            if not set_schedule_active(
                self.profile_id,
                schedule_id,
                key,
                False
            ):
                raise ValueError()

            self.reload()

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zarchiwizować terminu."
                )

    def clear_data(self):

        self.entries = []

        self.table.clearSelection()
        self.table.clearContents()
        self.table.setRowCount(0)

        self.profile_label.clear()
        self.progress_label.clear()
        self.progress.setValue(0)
        self.status_label.clear()

        self.buttons["add"].setEnabled(False)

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

        self.session.locked.disconnect(self.on_locked)
