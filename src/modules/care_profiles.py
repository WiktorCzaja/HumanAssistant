from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFormLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QTextEdit,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QMessageBox
)

from modules.care_profile import (
    DISABILITY_LEVELS,
    validate_profile
)

from modules.care_profile_repository import (
    add_profile,
    get_profiles,
    get_profile,
    update_profile,
    set_profile_active
)


class CareProfileForm(QDialog):

    def __init__(
        self, session, profile_id=None,
        readonly=False, parent=None
    ):

        super().__init__(parent)

        self.session = session
        self.profile_id = profile_id
        self.readonly = readonly
        self._cleaned_up = False

        self.setWindowTitle(
            "Szczegóły profilu" if readonly else
            "Edytuj profil" if profile_id else
            "Dodaj podopiecznego"
        )

        self.resize(900, 780)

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

        self.birth_input = QLineEdit()
        self.birth_input.setMaxLength(10)
        self.birth_input.setPlaceholderText("RRRR-MM-DD")

        self.address_input = QLineEdit()
        self.address_input.setMaxLength(500)

        self.phone_input = QLineEdit()
        self.phone_input.setMaxLength(50)

        self.disability_input = QComboBox()

        for value, label in DISABILITY_LEVELS.items():
            self.disability_input.addItem(label, value)

        form.addRow("Imię i nazwisko:", self.name_input)
        form.addRow("Data urodzenia:", self.birth_input)
        form.addRow("Adres:", self.address_input)
        form.addRow("Telefon:", self.phone_input)

        form.addRow(
            "Stopień niepełnosprawności:",
            self.disability_input
        )

        layout.addLayout(form)

        self.health_input = QTextEdit()
        self.care_input = QTextEdit()
        self.notes_input = QTextEdit()

        for label, field in (
            ("Informacje o stanie zdrowia", self.health_input),
            ("Zakres wymaganej opieki", self.care_input),
            ("Dodatkowe uwagi", self.notes_input)
        ):

            field.setAcceptRichText(False)
            field.setMinimumHeight(90)

            layout.addWidget(QLabel(label))
            layout.addWidget(field, 1)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        controls = QHBoxLayout()

        self.save_button = QPushButton("Zapisz")
        self.back_button = QPushButton("Powrót")

        controls.addWidget(self.save_button)
        controls.addWidget(self.back_button)

        layout.addLayout(controls)

        self.save_button.clicked.connect(self.save_profile)
        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        if profile_id is not None:

            try:

                profile = get_profile(
                    profile_id,
                    self.session.get_master_key()
                )

                self.session.get_master_key()

                if profile is None:
                    raise ValueError()

                self.name_input.setText(profile["name"])
                self.birth_input.setText(profile["birth_date"])
                self.address_input.setText(profile["address"])
                self.phone_input.setText(profile["phone"])

                self.disability_input.setCurrentIndex(
                    self.disability_input.findData(
                        profile["disability"]
                    )
                )

                self.health_input.setPlainText(
                    profile["health_information"]
                )

                self.care_input.setPlainText(
                    profile["care_requirements"]
                )

                self.notes_input.setPlainText(
                    profile["notes"]
                )

            except Exception:

                self.clear_fields()
                self.save_button.setEnabled(False)

                self.status_label.setText(
                    "Nie udało się odczytać profilu."
                )

        if readonly:

            for field in self.text_fields():
                field.setReadOnly(True)

            self.disability_input.setEnabled(False)
            self.save_button.hide()

    def text_fields(self):

        return (
            self.name_input,
            self.birth_input,
            self.address_input,
            self.phone_input,
            self.health_input,
            self.care_input,
            self.notes_input
        )

    def save_profile(self):

        if (
            self.readonly
            or self._cleaned_up
            or not self.save_button.isEnabled()
        ):
            return

        try:

            data = validate_profile(
                name=self.name_input.text(),
                birth_date=self.birth_input.text(),
                address=self.address_input.text(),
                phone=self.phone_input.text(),
                disability=self.disability_input.currentData(),
                health_information=self.health_input.toPlainText(),
                care_requirements=self.care_input.toPlainText(),
                notes=self.notes_input.toPlainText()
            )

        except ValueError as error:

            self.status_label.setText(str(error))
            return

        self.save_button.setEnabled(False)

        try:

            key = self.session.get_master_key()

            if self.profile_id is None:

                profiles = get_profiles(
                    key, include_inactive=True
                )

                normalized_name = " ".join(
                    data["name"].casefold().split()
                )

                duplicate = any(
                    " ".join(
                        profile["name"].casefold().split()
                    ) == normalized_name
                    and (
                        not data["birth_date"]
                        or not profile["birth_date"]
                        or profile["birth_date"] == data["birth_date"]
                    )
                    for profile in profiles
                )

                profiles.clear()
                self.session.get_master_key()

                if duplicate:

                    confirmation = QMessageBox(self)

                    confirmation.setWindowTitle(
                        "Możliwy duplikat"
                    )

                    confirmation.setText(
                        "Istnieje już podobny profil "
                        "aktywny lub archiwalny."
                    )

                    confirmation.setInformativeText(
                        "Czy mimo to utworzyć nowy profil?"
                    )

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

                key = self.session.get_master_key()

                add_profile(key, **data)

            else:

                data.pop("active")

                if not update_profile(
                    self.profile_id, key, **data
                ):
                    raise ValueError()

            self.accept()

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zapisać profilu."
                )

        finally:

            if (
                not self._cleaned_up
                and self.session.is_unlocked()
            ):
                self.save_button.setEnabled(True)

    def clear_fields(self):

        for field in self.text_fields():
            field.clear()

        self.disability_input.setCurrentIndex(0)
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


class CareProfilesDialog(QDialog):

    def __init__(self, session, parent=None):

        super().__init__(parent)

        self.session = session
        self.profiles = []
        self._cleaned_up = False

        self.setWindowTitle("Profile podopiecznych")
        self.resize(1100, 780)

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

        title = QLabel("Profile podopiecznych")
        title.setObjectName("title")

        layout.addWidget(title)

        filters = QHBoxLayout()

        self.search_input = QLineEdit()

        self.search_input.setPlaceholderText(
            "Szukaj podopiecznego..."
        )

        self.filter_input = QComboBox()

        self.filter_input.addItem("Aktywne", "active")
        self.filter_input.addItem("Archiwalne", "archived")
        self.filter_input.addItem("Wszystkie", "all")

        filters.addWidget(self.search_input, 1)
        filters.addWidget(self.filter_input)

        layout.addLayout(filters)

        self.table = QTableWidget(0, 3)

        self.table.setHorizontalHeaderLabels([
            "Imię i nazwisko",
            "Stopień niepełnosprawności",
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

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        for column in (1, 2):

            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        self.buttons = {}

        grid = QGridLayout()

        actions = [
            ("add", "Dodaj podopiecznego", self.add_new),
            ("edit", "Edytuj profil", self.edit_selected),
            ("details", "Szczegóły profilu", self.show_details),
            ("archive", "Archiwizuj profil", self.archive_selected),
            ("restore", "Przywróć profil", self.restore_selected),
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

        self.filter_input.currentIndexChanged.connect(
            self.apply_filters
        )

        self.table.itemSelectionChanged.connect(
            self.update_buttons
        )

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.reload_profiles()

    def reload_profiles(self):

        self.profiles = []

        try:

            profiles = get_profiles(
                self.session.get_master_key(),
                include_inactive=True
            )

            self.session.get_master_key()

            self.profiles = profiles

            self.apply_filters()

        except Exception:

            self.table.setRowCount(0)

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się pobrać profili."
                )

            self.update_buttons()

    def apply_filters(self, *args):

        if not self.session.is_unlocked():
            return

        search = self.search_input.text().casefold()
        mode = self.filter_input.currentData()

        self.table.setRowCount(0)

        for profile in self.profiles:

            if search not in profile["name"].casefold():
                continue

            if mode == "active" and not profile["active"]:
                continue

            if mode == "archived" and profile["active"]:
                continue

            row = self.table.rowCount()
            self.table.insertRow(row)

            name = QTableWidgetItem(profile["name"])

            name.setData(
                Qt.ItemDataRole.UserRole,
                profile["id"]
            )

            self.table.setItem(row, 0, name)

            self.table.setItem(
                row, 1,
                QTableWidgetItem(
                    DISABILITY_LEVELS[profile["disability"]]
                )
            )

            self.table.setItem(
                row, 2,
                QTableWidgetItem(
                    "Aktywny" if profile["active"]
                    else "Archiwalny"
                )
            )

        self.status_label.setText(
            f"Wyświetlone profile: {self.table.rowCount()}"
        )

        self.update_buttons()

    def selected_profile(self):

        if not self.session.is_unlocked():
            return None

        rows = self.table.selectionModel().selectedRows(0)

        if len(rows) != 1:
            return None

        item = self.table.item(rows[0].row(), 0)

        if item is None:
            return None

        profile_id = item.data(Qt.ItemDataRole.UserRole)

        return next(
            (
                profile for profile in self.profiles
                if profile["id"] == profile_id
            ),
            None
        )

    def update_buttons(self, *args):

        unlocked = self.session.is_unlocked()
        profile = self.selected_profile()

        active = (
            profile is not None and profile["active"]
        )

        self.buttons["add"].setEnabled(unlocked)

        self.buttons["edit"].setEnabled(
            unlocked and active
        )

        self.buttons["details"].setEnabled(
            unlocked and profile is not None
        )

        self.buttons["archive"].setEnabled(
            unlocked and active
        )

        self.buttons["restore"].setEnabled(
            unlocked and profile is not None and not active
        )

    def open_form(self, profile_id=None, readonly=False):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        dialog = CareProfileForm(
            self.session,
            profile_id,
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
            self.reload_profiles()

    def add_new(self):

        self.open_form()

    def edit_selected(self):

        profile = self.selected_profile()

        if profile and profile["active"]:
            self.open_form(profile["id"])

    def show_details(self):

        profile = self.selected_profile()

        if profile:
            self.open_form(profile["id"], True)

    def archive_selected(self):

        self.change_active(False)

    def restore_selected(self):

        self.change_active(True)

    def change_active(self, active):

        self.session.check_timeout()

        profile = self.selected_profile()

        if profile is None or profile["active"] == active:
            return

        profile_id = profile["id"]

        message = (
            "Przywrócić wybrany profil?\n\n"
            "Przypomnienia wymagają ponownego włączenia."
            if active else
            "Przenieść wybrany profil do archiwum?\n\n"
            "Historia zostanie zachowana. "
            "Przypomnienia zostaną wyłączone."
        )

        answer = QMessageBox.question(
            self,
            "Potwierdzenie",
            message,
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:

            if not set_profile_active(
                profile_id,
                self.session.get_master_key(),
                active
            ):
                raise ValueError()

            self.reload_profiles()

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zmienić statusu profilu."
                )

    def on_locked(self, reason):

        self.profiles.clear()
        self.table.setRowCount(0)
        self.search_input.clear()
        self.status_label.clear()

        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True

        self.profiles.clear()
        self.table.setRowCount(0)
        self.search_input.clear()
        self.status_label.clear()

        self.session.locked.disconnect(self.on_locked)
