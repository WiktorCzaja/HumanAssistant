from datetime import datetime

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QPushButton,
    QComboBox, QSpinBox, QLineEdit,
    QTextEdit, QDateTimeEdit, QCheckBox
)

from modules.care_history import CARE_HISTORY_STATUSES
from modules.care_profile_repository import get_profile
from modules.care_task_repository import get_tasks
from modules.care_history_repository import (
    add_history, get_history_entry, update_history
)


class CareHistoryForm(QDialog):

    def __init__(
        self, session, profile_id,
        history_id=None, readonly=False,
        parent=None
    ):
        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.history_id = history_id
        self.readonly = readonly
        self._cleaned_up = False
        self._loaded = False

        self.setWindowTitle(
            "Szczegóły wpisu" if readonly else
            "Edytuj wpis" if history_id else
            "Dodaj wpis historii"
        )

        self.resize(850, 700)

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

        title = QLabel(self.windowTitle())
        title.setObjectName("title")
        layout.addWidget(title)

        self.source_label = QLabel()
        layout.addWidget(self.source_label)

        form = QFormLayout()

        self.task_input = QComboBox()

        self.scheduled_enabled = QCheckBox(
            "Określ termin czynności"
        )

        self.scheduled_input = QDateTimeEdit()
        self.scheduled_input.setCalendarPopup(True)
        self.scheduled_input.setDisplayFormat(
            "dd.MM.yyyy HH:mm"
        )
        self.scheduled_input.setDateTime(
            QDateTime.currentDateTime()
        )

        self.recorded_label = QLabel()

        self.status_input = QComboBox()

        for value, label in CARE_HISTORY_STATUSES.items():
            self.status_input.addItem(label, value)

        self.duration_input = QSpinBox()
        self.duration_input.setRange(0, 1440)
        self.duration_input.setSuffix(" min")
        self.duration_input.setSpecialValueText(
            "Nie określono"
        )

        self.caregiver_input = QLineEdit()
        self.caregiver_input.setMaxLength(200)

        form.addRow("Czynność:", self.task_input)
        form.addRow(self.scheduled_enabled)
        form.addRow("Termin:", self.scheduled_input)
        form.addRow("Data zapisu:", self.recorded_label)
        form.addRow("Status:", self.status_input)
        form.addRow("Czas wykonania:", self.duration_input)
        form.addRow("Opiekun:", self.caregiver_input)

        layout.addLayout(form)
        layout.addWidget(QLabel("Uwagi"))

        self.notes_input = QTextEdit()
        self.notes_input.setAcceptRichText(False)
        layout.addWidget(self.notes_input, 1)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        layout.addWidget(self.status_label)

        controls = QHBoxLayout()

        self.save_button = QPushButton("Zapisz")
        self.back_button = QPushButton("Powrót")

        controls.addWidget(self.save_button)
        controls.addWidget(self.back_button)

        layout.addLayout(controls)

        self.save_button.setEnabled(False)

        self.scheduled_enabled.toggled.connect(
            self.update_controls
        )

        self.save_button.clicked.connect(self.save)
        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.load_data()
        self.update_controls()

    def load_data(self):

        try:

            key = self.session.get_master_key()

            profile = get_profile(self.profile_id, key)

            if profile is None:
                raise ValueError()

            if not profile["active"] and not self.readonly:
                raise ValueError()

            if self.history_id:

                entry = get_history_entry(
                    self.profile_id,
                    self.history_id,
                    key
                )

                if entry is None:
                    raise ValueError()

                self.session.get_master_key()

                self.task_input.addItem(
                    entry["task_name"],
                    entry["task_id"]
                )

                self.source_label.setText(
                    "Wpis z harmonogramu"
                    if entry.get("schedule_id")
                    else "Wpis ręczny"
                )

                self.recorded_label.setText(
                    datetime.fromisoformat(
                        entry["recorded_at"]
                    ).strftime("%d.%m.%Y %H:%M:%S")
                )

                if entry["scheduled_at"]:

                    self.scheduled_enabled.setChecked(True)

                    self.scheduled_input.setDateTime(
                        QDateTime.fromString(
                            entry["scheduled_at"],
                            Qt.DateFormat.ISODate
                        )
                    )

                self.status_input.setCurrentIndex(
                    self.status_input.findData(
                        entry["status"]
                    )
                )

                self.duration_input.setValue(
                    entry["duration_minutes"]
                )

                self.caregiver_input.setText(
                    entry["caregiver"]
                )

                self.notes_input.setPlainText(
                    entry["notes"]
                )

            else:

                tasks = get_tasks(
                    self.profile_id, key
                )

                self.session.get_master_key()

                for task in tasks:
                    self.task_input.addItem(
                        task["name"],
                        task["id"]
                    )

                self.source_label.setText("Wpis ręczny")

                self.recorded_label.setText(
                    "Zostanie ustalona przy zapisie"
                )

            self._loaded = True

            if not self.task_input.count():
                self.status_label.setText(
                    "Brak aktywnych czynności."
                )

        except Exception:

            self.clear_fields()

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się odczytać danych."
                )

    def update_controls(self, *args):

        editable = (
            self._loaded
            and not self.readonly
            and not self._cleaned_up
            and self.session.is_unlocked()
        )

        new_entry = editable and not self.history_id

        self.task_input.setEnabled(new_entry)
        self.scheduled_enabled.setEnabled(new_entry)

        self.scheduled_input.setEnabled(
            new_entry
            and self.scheduled_enabled.isChecked()
        )

        self.status_input.setEnabled(editable)
        self.duration_input.setEnabled(editable)

        self.caregiver_input.setReadOnly(not editable)
        self.notes_input.setReadOnly(not editable)

        self.save_button.setVisible(not self.readonly)

        self.save_button.setEnabled(
            editable and self.task_input.count() > 0
        )

    def save(self):

        if (
            self._cleaned_up
            or self.readonly
            or not self._loaded
            or not self.save_button.isEnabled()
        ):
            return

        self.save_button.setEnabled(False)

        try:

            key = self.session.get_master_key()

            fields = {
                "status": self.status_input.currentData(),
                "duration_minutes": self.duration_input.value(),
                "caregiver": self.caregiver_input.text(),
                "notes": self.notes_input.toPlainText()
            }

            if self.history_id:

                if not update_history(
                    self.profile_id,
                    self.history_id,
                    key,
                    **fields
                ):
                    raise ValueError("Wpis nie istnieje.")

            else:

                scheduled_at = ""

                if self.scheduled_enabled.isChecked():

                    scheduled_at = (
                        self.scheduled_input.dateTime()
                        .toString("yyyy-MM-ddTHH:mm:ss")
                    )

                    if (
                        datetime.fromisoformat(scheduled_at)
                        > datetime.now()
                    ):
                        raise ValueError(
                            "Termin nie może być przyszły."
                        )

                task_id = self.task_input.currentData()

                if task_id is None:
                    raise ValueError("Wybierz czynność.")

                add_history(
                    self.profile_id,
                    task_id,
                    key,
                    scheduled_at=scheduled_at,
                    **fields
                )

            self.accept()

        except ValueError as error:

            if self.session.is_unlocked():
                self.status_label.setText(str(error))

        except Exception:

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się zapisać historii."
                )

        finally:

            if not self._cleaned_up:
                self.update_controls()

    def clear_fields(self):

        self._loaded = False

        self.task_input.clear()
        self.source_label.clear()
        self.recorded_label.clear()
        self.caregiver_input.clear()
        self.notes_input.clear()
        self.status_label.clear()

        self.duration_input.setValue(0)
        self.status_input.setCurrentIndex(0)
        self.scheduled_enabled.setChecked(False)

        self.scheduled_input.setDateTime(
            QDateTime.currentDateTime()
        )

        self.save_button.setEnabled(False)

    def on_locked(self, reason):

        self.clear_fields()
        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True
        self.clear_fields()

        self.profile_id = None
        self.history_id = None

        self.session.locked.disconnect(self.on_locked)
