from PySide6.QtCore import QDate, QTime

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QPushButton,
    QComboBox, QDateEdit, QTimeEdit,
    QCheckBox, QSpinBox, QTextEdit
)

from modules.care_schedule import (
    CARE_RECURRENCES,
    CARE_WEEKDAYS,
    validate_schedule
)

from modules.care_task_repository import get_tasks

from modules.care_schedule_repository import (
    add_schedule,
    get_schedule,
    update_schedule
)


class CareScheduleForm(QDialog):

    def __init__(
        self, session, profile_id,
        schedule_id=None, day=None, parent=None
    ):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.schedule_id = schedule_id
        self._cleaned_up = False

        self.setWindowTitle(
            "Edytuj termin" if schedule_id else
            "Dodaj do harmonogramu"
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

        form = QFormLayout()

        self.task_input = QComboBox()

        self.start_input = QDateEdit()
        self.start_input.setCalendarPopup(True)
        self.start_input.setDisplayFormat("dd.MM.yyyy")
        self.start_input.setDate(
            QDate(day.year, day.month, day.day)
            if day else QDate.currentDate()
        )

        self.time_input = QTimeEdit()
        self.time_input.setDisplayFormat("HH:mm")
        self.time_input.setTime(QTime(8, 0))

        self.recurrence_input = QComboBox()

        for value, label in CARE_RECURRENCES.items():
            self.recurrence_input.addItem(label, value)

        self.recurrence_input.setCurrentIndex(
            self.recurrence_input.findData("daily")
        )

        self.end_enabled = QCheckBox(
            "Ustaw datę zakończenia"
        )

        self.end_input = QDateEdit()
        self.end_input.setCalendarPopup(True)
        self.end_input.setDisplayFormat("dd.MM.yyyy")
        self.end_input.setDate(
            self.start_input.date().addMonths(1)
        )

        form.addRow("Czynność:", self.task_input)
        form.addRow("Data rozpoczęcia:", self.start_input)
        form.addRow("Godzina:", self.time_input)
        form.addRow("Powtarzanie:", self.recurrence_input)
        form.addRow(self.end_enabled)
        form.addRow("Data zakończenia:", self.end_input)

        layout.addLayout(form)

        self.weekday_label = QLabel("Dni tygodnia")
        layout.addWidget(self.weekday_label)

        weekdays = QHBoxLayout()
        self.weekday_inputs = {}

        for value, label in CARE_WEEKDAYS.items():

            checkbox = QCheckBox(label[:3])
            checkbox.setToolTip(label)

            self.weekday_inputs[value] = checkbox
            weekdays.addWidget(checkbox)

        layout.addLayout(weekdays)

        self.reminder_enabled = QCheckBox(
            "Włącz przypomnienie"
        )

        layout.addWidget(self.reminder_enabled)

        reminder_layout = QHBoxLayout()

        reminder_layout.addWidget(
            QLabel("Przypomnij wcześniej:")
        )

        self.reminder_minutes = QSpinBox()
        self.reminder_minutes.setRange(0, 1440)
        self.reminder_minutes.setValue(15)
        self.reminder_minutes.setSuffix(" min")
        self.reminder_minutes.setSpecialValueText(
            "W chwili rozpoczęcia"
        )

        reminder_layout.addWidget(self.reminder_minutes)

        layout.addLayout(reminder_layout)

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

        self.recurrence_input.currentIndexChanged.connect(
            self.update_controls
        )

        self.end_enabled.toggled.connect(
            self.update_controls
        )

        self.reminder_enabled.toggled.connect(
            self.update_controls
        )

        self.save_button.clicked.connect(self.save_schedule)
        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.load_data()
        self.update_controls()

    def load_data(self):

        try:

            key = self.session.get_master_key()

            tasks = get_tasks(self.profile_id, key)

            schedule = None

            if self.schedule_id:

                schedule = get_schedule(
                    self.profile_id,
                    self.schedule_id,
                    key
                )

                if schedule is None:
                    raise ValueError()

            self.session.get_master_key()

            for task in tasks:

                self.task_input.addItem(
                    task["name"],
                    task["id"]
                )

            if schedule:

                index = self.task_input.findData(
                    schedule["task_id"]
                )

                if index < 0:
                    raise ValueError()

                self.task_input.setCurrentIndex(index)
                self.task_input.setEnabled(False)

                self.start_input.setDate(
                    QDate.fromString(
                        schedule["start_date"],
                        "yyyy-MM-dd"
                    )
                )

                self.time_input.setTime(
                    QTime.fromString(
                        schedule["scheduled_time"],
                        "HH:mm"
                    )
                )

                self.recurrence_input.setCurrentIndex(
                    self.recurrence_input.findData(
                        schedule["recurrence"]
                    )
                )

                self.end_enabled.setChecked(
                    bool(schedule["end_date"])
                )

                if schedule["end_date"]:

                    self.end_input.setDate(
                        QDate.fromString(
                            schedule["end_date"],
                            "yyyy-MM-dd"
                        )
                    )

                for value, checkbox in (
                    self.weekday_inputs.items()
                ):

                    checkbox.setChecked(
                        value in schedule["weekdays"]
                    )

                self.reminder_enabled.setChecked(
                    schedule["reminder_enabled"]
                )

                self.reminder_minutes.setValue(
                    schedule["reminder_minutes"]
                )

                self.notes_input.setPlainText(
                    schedule["notes"]
                )

            if self.task_input.count() == 0:

                self.save_button.setEnabled(False)

                self.status_label.setText(
                    "Najpierw dodaj czynność opiekuńczą."
                )

        except Exception:

            self.clear_fields()
            self.save_button.setEnabled(False)

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się odczytać danych."
                )

    def update_controls(self, *args):

        recurrence = self.recurrence_input.currentData()

        weekly = recurrence == "weekly"
        recurring = recurrence != "once"

        self.weekday_label.setVisible(weekly)

        for checkbox in self.weekday_inputs.values():
            checkbox.setVisible(weekly)

        self.end_enabled.setEnabled(recurring)

        self.end_input.setEnabled(
            recurring and self.end_enabled.isChecked()
        )

        self.reminder_minutes.setEnabled(
            self.reminder_enabled.isChecked()
        )

    def save_schedule(self):

        if (
            self._cleaned_up
            or not self.save_button.isEnabled()
        ):
            return

        try:

            recurrence = self.recurrence_input.currentData()

            end_date = ""

            if (
                recurrence != "once"
                and self.end_enabled.isChecked()
            ):

                end_date = self.end_input.date().toString(
                    "yyyy-MM-dd"
                )

            data = validate_schedule(
                start_date=self.start_input.date().toString(
                    "yyyy-MM-dd"
                ),
                scheduled_time=self.time_input.time().toString(
                    "HH:mm"
                ),
                recurrence=recurrence,
                weekdays=[
                    value
                    for value, checkbox
                    in self.weekday_inputs.items()
                    if checkbox.isChecked()
                ],
                end_date=end_date,
                reminder_minutes=self.reminder_minutes.value(),
                reminder_enabled=self.reminder_enabled.isChecked(),
                notes=self.notes_input.toPlainText()
            )

        except ValueError as error:

            self.status_label.setText(str(error))
            return

        try:

            key = self.session.get_master_key()

            if self.schedule_id:

                data.pop("active")

                if not update_schedule(
                    self.profile_id,
                    self.schedule_id,
                    key,
                    **data
                ):
                    raise ValueError()

            else:

                task_id = self.task_input.currentData()

                if task_id is None:
                    raise ValueError()

                add_schedule(
                    self.profile_id,
                    task_id,
                    key,
                    **data
                )

            self.accept()

        except ValueError as error:

            if self.session.is_unlocked():
                self.status_label.setText(str(error))

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zapisać terminu."
                )

    def clear_fields(self):

        self.task_input.clear()
        self.notes_input.clear()
        self.status_label.clear()

        self.start_input.setDate(QDate.currentDate())
        self.end_input.setDate(QDate.currentDate())
        self.time_input.setTime(QTime(0, 0))

        self.reminder_enabled.setChecked(False)
        self.reminder_minutes.setValue(0)
        self.end_enabled.setChecked(False)

        for checkbox in self.weekday_inputs.values():
            checkbox.setChecked(False)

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
