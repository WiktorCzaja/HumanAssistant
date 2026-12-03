from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QPushButton,
    QComboBox, QSpinBox, QLineEdit, QTextEdit
)

from modules.care_history import CARE_HISTORY_STATUSES

from modules.care_history_repository import (
    record_schedule_occurrence,
    update_history
)


class CareOccurrenceForm(QDialog):

    def __init__(
        self, session, profile_id,
        entry, day, parent=None
    ):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.schedule_id = entry["id"]
        self.day = day
        self._cleaned_up = False

        previous = entry.get("history")

        self.history_id = (
            previous["id"] if previous else None
        )

        self.setWindowTitle(
            "Edytuj wykonanie" if previous
            else "Zapisz wykonanie"
        )

        self.resize(800, 600)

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

        self.task_label = QLabel(
            entry["task_name"]
        )

        self.task_label.setWordWrap(True)
        layout.addWidget(self.task_label)

        self.date_label = QLabel(
            day.strftime("%d.%m.%Y")
            + "   "
            + entry["scheduled_time"]
        )

        layout.addWidget(self.date_label)

        form = QFormLayout()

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

        layout.addWidget(self.status_label)

        controls = QHBoxLayout()

        self.save_button = QPushButton("Zapisz")
        self.back_button = QPushButton("Powrót")

        controls.addWidget(self.save_button)
        controls.addWidget(self.back_button)

        layout.addLayout(controls)

        if previous:

            self.status_input.setCurrentIndex(
                self.status_input.findData(
                    previous["status"]
                )
            )

            self.duration_input.setValue(
                previous["duration_minutes"]
            )

            self.caregiver_input.setText(
                previous["caregiver"]
            )

            self.notes_input.setPlainText(
                previous["notes"]
            )

        self.save_button.clicked.connect(self.save)
        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        if not self.session.is_unlocked():
            self.on_locked("Sejf zablokowany.")

    def save(self):

        if self._cleaned_up:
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
                    raise ValueError(
                        "Wpis historii nie istnieje."
                    )

            else:

                record_schedule_occurrence(
                    self.profile_id,
                    self.schedule_id,
                    key,
                    self.day,
                    **fields
                )

            self.accept()

        except ValueError as error:

            if self.session.is_unlocked():
                self.status_label.setText(str(error))

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zapisać wykonania."
                )

        finally:

            if (
                not self._cleaned_up
                and self.session.is_unlocked()
            ):

                self.save_button.setEnabled(True)

    def clear_fields(self):

        self.task_label.clear()
        self.date_label.clear()
        self.caregiver_input.clear()
        self.notes_input.clear()
        self.status_label.clear()
        self.duration_input.setValue(0)
        self.status_input.setCurrentIndex(0)

        self.history_id = None
        self.schedule_id = None
        self.profile_id = None
        self.day = None

    def on_locked(self, reason):

        self.clear_fields()
        self.save_button.setEnabled(False)
        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True
        self.clear_fields()

        self.session.locked.disconnect(self.on_locked)
