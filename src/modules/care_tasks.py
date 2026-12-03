from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QGridLayout, QFormLayout, QLabel,
    QPushButton, QLineEdit, QTextEdit,
    QComboBox, QSpinBox, QTableWidget,
    QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox
)

from modules.care_task import (
    CARE_TASK_CATEGORIES,
    CARE_ASSISTANCE_LEVELS,
    validate_task
)

from modules.care_task_repository import (
    add_task, get_tasks, get_task,
    update_task, set_task_active
)

from modules.care_profile_repository import get_profile


class CareTaskForm(QDialog):

    def __init__(
        self, session, profile_id,
        task_id=None, readonly=False, parent=None
    ):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.task_id = task_id
        self.readonly = readonly
        self._cleaned_up = False

        self.setWindowTitle(
            "Szczegóły czynności" if readonly else
            "Edytuj czynność" if task_id else
            "Dodaj czynność"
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

        form = QFormLayout()

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(200)

        self.category_input = QComboBox()

        for value, label in CARE_TASK_CATEGORIES.items():
            self.category_input.addItem(label, value)

        self.category_input.setCurrentIndex(
            self.category_input.findData("other")
        )

        self.duration_input = QSpinBox()
        self.duration_input.setRange(0, 1440)
        self.duration_input.setSuffix(" min")
        self.duration_input.setSpecialValueText("Nie określono")

        self.assistance_input = QComboBox()

        for value, label in CARE_ASSISTANCE_LEVELS.items():
            self.assistance_input.addItem(label, value)

        self.assistance_input.setCurrentIndex(
            self.assistance_input.findData("partial")
        )

        form.addRow("Nazwa czynności:", self.name_input)
        form.addRow("Kategoria:", self.category_input)
        form.addRow("Przewidywany czas:", self.duration_input)
        form.addRow("Zakres pomocy:", self.assistance_input)

        layout.addLayout(form)

        layout.addWidget(QLabel("Opis czynności"))

        self.description_input = QTextEdit()
        self.description_input.setAcceptRichText(False)

        layout.addWidget(self.description_input, 1)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        controls = QHBoxLayout()

        self.save_button = QPushButton("Zapisz")
        self.back_button = QPushButton("Powrót")

        controls.addWidget(self.save_button)
        controls.addWidget(self.back_button)

        layout.addLayout(controls)

        self.save_button.clicked.connect(self.save_task)
        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        if task_id is not None:

            try:

                task = get_task(
                    profile_id, task_id,
                    session.get_master_key()
                )

                session.get_master_key()

                if task is None:
                    raise ValueError()

                self.name_input.setText(task["name"])

                self.category_input.setCurrentIndex(
                    self.category_input.findData(
                        task["category"]
                    )
                )

                self.duration_input.setValue(
                    task["duration_minutes"]
                )

                self.assistance_input.setCurrentIndex(
                    self.assistance_input.findData(
                        task["assistance"]
                    )
                )

                self.description_input.setPlainText(
                    task["description"]
                )

            except Exception:

                self.clear_fields()
                self.save_button.setEnabled(False)

                if session.is_unlocked():
                    self.status_label.setText(
                        "Nie udało się odczytać czynności."
                    )

        if readonly:

            self.name_input.setReadOnly(True)
            self.description_input.setReadOnly(True)
            self.duration_input.setReadOnly(True)
            self.category_input.setEnabled(False)
            self.assistance_input.setEnabled(False)
            self.save_button.hide()

    def save_task(self):

        if self.readonly or self._cleaned_up:
            return

        try:

            data = validate_task(
                name=self.name_input.text(),
                category=self.category_input.currentData(),
                duration_minutes=self.duration_input.value(),
                assistance=self.assistance_input.currentData(),
                description=self.description_input.toPlainText()
            )

        except ValueError as error:

            self.status_label.setText(str(error))
            return

        try:

            key = self.session.get_master_key()

            if self.task_id is None:

                add_task(self.profile_id, key, **data)

            else:

                data.pop("active")

                if not update_task(
                    self.profile_id,
                    self.task_id,
                    key,
                    **data
                ):
                    raise ValueError()

            self.accept()

        except Exception:

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się zapisać czynności."
                )

    def clear_fields(self):

        self.name_input.clear()
        self.description_input.clear()
        self.duration_input.setValue(0)
        self.category_input.setCurrentIndex(0)
        self.assistance_input.setCurrentIndex(0)
        self.status_label.clear()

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


class CareTasksDialog(QDialog):

    def __init__(self, session, profile_id, parent=None):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.tasks = []
        self._cleaned_up = False
        self.profile_active = False

        self.setWindowTitle("Czynności opiekuńcze")
        self.resize(1150, 780)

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

        title = QLabel("Czynności opiekuńcze")
        title.setObjectName("title")
        layout.addWidget(title)

        self.profile_label = QLabel()
        layout.addWidget(self.profile_label)

        filters = QHBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Szukaj czynności..."
        )

        self.category_filter = QComboBox()
        self.category_filter.addItem(
            "Wszystkie kategorie", None
        )

        for value, label in CARE_TASK_CATEGORIES.items():
            self.category_filter.addItem(label, value)

        self.status_filter = QComboBox()
        self.status_filter.addItem("Aktywne", "active")
        self.status_filter.addItem("Archiwalne", "archived")
        self.status_filter.addItem("Wszystkie", "all")

        filters.addWidget(self.search_input, 1)
        filters.addWidget(self.category_filter)
        filters.addWidget(self.status_filter)

        layout.addLayout(filters)

        self.table = QTableWidget(0, 5)

        self.table.setHorizontalHeaderLabels([
            "Czynność", "Kategoria", "Czas",
            "Zakres pomocy", "Status"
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

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        for column in range(1, 5):

            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.buttons = {}

        grid = QGridLayout()

        actions = [
            ("add", "Dodaj czynność", self.add_new),
            ("edit", "Edytuj czynność", self.edit_selected),
            ("details", "Szczegóły", self.show_details),
            ("archive", "Archiwizuj", self.archive_selected),
            ("restore", "Przywróć", self.restore_selected),
            ("back", "Powrót", self.reject)
        ]

        for index, (name, label, callback) in enumerate(actions):

            button = QPushButton(label)
            button.setMinimumHeight(60)
            button.clicked.connect(callback)

            self.buttons[name] = button

            grid.addWidget(
                button, index // 2, index % 2
            )

        layout.addLayout(grid)

        self.status_label = QLabel()
        layout.addWidget(self.status_label)

        self.search_input.textChanged.connect(
            self.apply_filters
        )

        self.category_filter.currentIndexChanged.connect(
            self.apply_filters
        )

        self.status_filter.currentIndexChanged.connect(
            self.apply_filters
        )

        self.table.itemSelectionChanged.connect(
            self.update_buttons
        )

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.reload_tasks()

    def reload_tasks(self):

        self.tasks = []
        self.profile_active = False
        self.profile_label.clear()
        self.table.setRowCount(0)

        try:

            key = self.session.get_master_key()

            profile = get_profile(self.profile_id, key)

            if profile is None:
                raise ValueError()

            tasks = get_tasks(
                self.profile_id, key,
                include_inactive=True
            )

            self.session.get_master_key()

            self.profile_active = profile["active"]

            self.profile_label.setText(
                "Podopieczny: " + profile["name"]
            )

            self.tasks = tasks
            self.apply_filters()

        except Exception:

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się pobrać czynności."
                )

            self.update_buttons()

    def apply_filters(self, *args):

        if self._cleaned_up or not self.session.is_unlocked():
            return

        search = self.search_input.text().casefold()
        category = self.category_filter.currentData()
        status = self.status_filter.currentData()

        self.table.setRowCount(0)

        for task in self.tasks:

            if search not in task["name"].casefold():
                continue

            if category and task["category"] != category:
                continue

            if status == "active" and not task["active"]:
                continue

            if status == "archived" and task["active"]:
                continue

            row = self.table.rowCount()
            self.table.insertRow(row)

            name = QTableWidgetItem(task["name"])

            name.setData(
                Qt.ItemDataRole.UserRole,
                task["id"]
            )

            self.table.setItem(row, 0, name)

            values = [
                CARE_TASK_CATEGORIES[task["category"]],
                f'{task["duration_minutes"]} min'
                if task["duration_minutes"] else "Nie określono",
                CARE_ASSISTANCE_LEVELS[task["assistance"]],
                "Aktywna" if task["active"] else "Archiwalna"
            ]

            for column, value in enumerate(values, 1):

                self.table.setItem(
                    row, column,
                    QTableWidgetItem(value)
                )

        self.status_label.setText(
            f"Wyświetlone czynności: {self.table.rowCount()}"
        )

        self.update_buttons()

    def selected_task(self):

        if not self.session.is_unlocked():
            return None

        rows = self.table.selectionModel().selectedRows(0)

        if len(rows) != 1:
            return None

        item = self.table.item(rows[0].row(), 0)

        if item is None:
            return None

        task_id = item.data(Qt.ItemDataRole.UserRole)

        return next(
            (
                task for task in self.tasks
                if task["id"] == task_id
            ),
            None
        )

    def update_buttons(self, *args):

        unlocked = self.session.is_unlocked()

        editable = unlocked and self.profile_active

        task = self.selected_task()

        active = task is not None and task["active"]

        self.buttons["add"].setEnabled(editable)

        self.buttons["edit"].setEnabled(
            editable and active
        )

        self.buttons["details"].setEnabled(
            unlocked and task is not None
        )

        self.buttons["archive"].setEnabled(
            editable and active
        )

        self.buttons["restore"].setEnabled(
            editable and task is not None and not active
        )

    def open_form(self, task_id=None, readonly=False):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        if not readonly and not self.profile_active:
            return

        dialog = CareTaskForm(
            self.session,
            self.profile_id,
            task_id,
            readonly,
            self
        )

        try:

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()

        if self.session.is_unlocked():
            self.reload_tasks()

    def add_new(self):

        self.open_form()

    def edit_selected(self):

        task = self.selected_task()

        if task and task["active"]:
            self.open_form(task["id"])

    def show_details(self):

        task = self.selected_task()

        if task:
            self.open_form(task["id"], True)

    def archive_selected(self):

        self.change_active(False)

    def restore_selected(self):

        self.change_active(True)

    def change_active(self, active):

        self.session.check_timeout()

        task = self.selected_task()

        if task is None or task["active"] == active:
            return

        task_id = task["id"]

        message = (
            "Przywrócić czynność?\n\n"
            "Przypomnienia wymagają ponownego włączenia."
            if active else
            "Przenieść czynność do archiwum?\n\n"
            "Historia zostanie zachowana. "
            "Przypomnienia zostaną wyłączone."
        )

        confirmation = QMessageBox(self)
        confirmation.setWindowTitle("Potwierdzenie")
        confirmation.setText(message)

        yes = confirmation.addButton(
            "Tak", QMessageBox.ButtonRole.YesRole
        )

        no = confirmation.addButton(
            "Nie", QMessageBox.ButtonRole.NoRole
        )

        confirmation.setDefaultButton(no)
        confirmation.setEscapeButton(no)

        def reject_confirmation(reason):
            confirmation.reject()

        self.session.locked.connect(reject_confirmation)

        try:

            confirmation.exec()

            accepted = confirmation.clickedButton() == yes

        finally:

            self.session.locked.disconnect(
                reject_confirmation
            )

            confirmation.deleteLater()

        if not accepted or not self.session.is_unlocked():
            return

        try:

            if not set_task_active(
                self.profile_id,
                task_id,
                self.session.get_master_key(),
                active
            ):
                raise ValueError()

            self.reload_tasks()

        except Exception:

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się zmienić statusu czynności."
                )

    def clear_data(self):

        self.tasks.clear()
        self.profile_active = False
        self.table.setRowCount(0)
        self.profile_label.clear()
        self.search_input.clear()
        self.status_label.clear()

    def on_locked(self, reason):

        self.clear_data()
        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True
        self.clear_data()

        self.session.locked.disconnect(self.on_locked)
