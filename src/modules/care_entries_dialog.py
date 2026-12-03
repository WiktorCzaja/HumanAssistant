from PySide6.QtCore import Qt

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QTableWidget,
    QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox
)

from modules.care_contact import CARE_CONTACT_TYPES
from modules.care_note import CARE_NOTE_CATEGORIES

from modules.care_contact_repository import (
    get_contacts, set_contact_active
)

from modules.care_note_repository import (
    get_notes, set_note_active
)

from modules.care_profile_repository import get_profile
from modules.care_entry_form import CareEntryForm


class CareEntriesDialog(QDialog):

    def __init__(
        self, session, profile_id, kind, parent=None
    ):

        super().__init__(parent)

        if kind not in ("contact", "note"):
            raise ValueError("Nieprawidlowy rodzaj wpisu.")

        self.session = session
        self.profile_id = profile_id
        self.kind = kind
        self.entries = []
        self.profile_active = False
        self._cleaned_up = False
        self._loaded = False

        contact = kind == "contact"

        self.categories = (
            CARE_CONTACT_TYPES if contact
            else CARE_NOTE_CATEGORIES
        )

        self.name_field = "name" if contact else "title"

        title = (
            "Kontakty" if contact
            else "Notatki opiekuna"
        )

        self.setWindowTitle(title)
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

        heading = QLabel(title)
        heading.setObjectName("title")
        layout.addWidget(heading)

        self.profile_label = QLabel()
        self.profile_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        layout.addWidget(self.profile_label)

        filters = QGridLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Szukaj...")

        self.category_input = QComboBox()
        self.category_input.addItem("Wszystkie", None)

        for value, label in self.categories.items():
            self.category_input.addItem(label, value)

        self.filter_input = QComboBox()
        self.filter_input.addItem("Aktywne", "active")
        self.filter_input.addItem("Archiwalne", "archived")
        self.filter_input.addItem("Wszystkie", "all")

        self.important_input = QComboBox()
        self.important_input.addItem("Wszystkie", False)
        self.important_input.addItem("Tylko ważne", True)

        filters.addWidget(QLabel("Szukaj"), 0, 0)
        filters.addWidget(self.search_input, 0, 1)
        filters.addWidget(QLabel("Kategoria"), 0, 2)
        filters.addWidget(self.category_input, 0, 3)

        filters.addWidget(QLabel("Stan"), 1, 0)
        filters.addWidget(self.filter_input, 1, 1)
        filters.addWidget(QLabel("Ważność"), 1, 2)
        filters.addWidget(self.important_input, 1, 3)

        layout.addLayout(filters)

        self.table = QTableWidget(0, 5)

        self.table.setHorizontalHeaderLabels([
            "Nazwa kontaktu" if contact else "Tytuł",
            "Kategoria",
            "Telefon" if contact else "Data",
            "Ważne",
            "Stan"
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
            0, QHeaderView.ResizeMode.Stretch
        )

        for column in range(1, 5):

            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        controls = QGridLayout()
        self.buttons = {}

        actions = [
            ("add", "Dodaj"),
            ("edit", "Edytuj"),
            ("details", "Szczegóły"),
            ("archive", "Archiwizuj"),
            ("restore", "Przywróć"),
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
        self.status_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)

        self.search_input.textChanged.connect(
            self.apply_filters
        )

        for widget in (
            self.category_input,
            self.filter_input,
            self.important_input
        ):

            widget.currentIndexChanged.connect(
                self.apply_filters
            )

        self.table.itemSelectionChanged.connect(
            self.update_buttons
        )

        self.buttons["add"].clicked.connect(
            lambda: self.open_form("add")
        )

        self.buttons["edit"].clicked.connect(
            lambda: self.open_form("edit")
        )

        self.buttons["details"].clicked.connect(
            lambda: self.open_form("details")
        )

        self.buttons["archive"].clicked.connect(
            lambda: self.change_active(False)
        )

        self.buttons["restore"].clicked.connect(
            lambda: self.change_active(True)
        )

        self.buttons["back"].clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.reload_entries()

    def reload_entries(self):

        if self._cleaned_up:
            return

        self._loaded = False
        self.entries.clear()
        self.table.setRowCount(0)
        self.profile_label.clear()
        self.profile_active = False

        try:

            key = self.session.get_master_key()

            profile = get_profile(self.profile_id, key)

            if not profile:
                raise ValueError()

            getter = (
                get_contacts if self.kind == "contact"
                else get_notes
            )

            entries = getter(
                self.profile_id,
                key,
                include_inactive=True
            )

            self.session.get_master_key()

            self.profile_active = profile["active"]

            self.profile_label.setText(
                "Podopieczny: " + profile["name"]
            )

            self.entries = entries
            self._loaded = True

            self.apply_filters()

        except Exception:

            self.clear_data()

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się odczytać danych."
                )

        self.update_buttons()

    def apply_filters(self, *args):

        if (
            self._cleaned_up
            or not self._loaded
            or not self.session.is_unlocked()
        ):
            return

        query = self.search_input.text().strip().casefold()
        category = self.category_input.currentData()
        state = self.filter_input.currentData()
        important = self.important_input.currentData()

        self.table.clearSelection()
        self.table.setRowCount(0)

        for entry in self.entries:

            if category and entry["category"] != category:
                continue

            if state == "active" and not entry["active"]:
                continue

            if state == "archived" and entry["active"]:
                continue

            if important and not entry["important"]:
                continue

            fields = (
                ("name", "phone", "email",
                 "institution", "specialization",
                 "address", "notes")
                if self.kind == "contact"
                else ("title", "content")
            )

            searchable = " ".join(
                entry.get(field, "") for field in fields
            ).casefold()

            if query and query not in searchable:
                continue

            row = self.table.rowCount()
            self.table.insertRow(row)

            values = [
                entry[self.name_field],
                self.categories[entry["category"]],
                entry.get("phone", "")
                if self.kind == "contact"
                else entry["note_date"],
                "Tak" if entry["important"] else "Nie",
                "Aktywny" if entry["active"]
                else "Archiwalny"
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(value)

                if column == 0:

                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        entry["id"]
                    )

                self.table.setItem(row, column, item)

        self.status_label.setText(
            f"Liczba wpisów: {self.table.rowCount()}"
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

        entry_id = item.data(Qt.ItemDataRole.UserRole)

        return next(
            (
                entry for entry in self.entries
                if entry["id"] == entry_id
            ),
            None
        )

    def update_buttons(self):

        ready = (
            self._loaded
            and not self._cleaned_up
            and self.session.is_unlocked()
        )

        editable = ready and self.profile_active
        entry = self.selected_entry() if ready else None

        active = bool(entry and entry["active"])
        archived = bool(entry and not entry["active"])

        self.buttons["add"].setEnabled(editable)

        self.buttons["edit"].setEnabled(
            editable and active
        )

        self.buttons["details"].setEnabled(
            ready and entry is not None
        )

        self.buttons["archive"].setEnabled(
            editable and active
        )

        self.buttons["restore"].setEnabled(
            editable and archived
        )

        for widget in (
            self.search_input,
            self.category_input,
            self.filter_input,
            self.important_input
        ):

            widget.setEnabled(ready)

    def open_form(self, mode):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        if mode not in ("add", "edit", "details"):
            return

        if not self.buttons[mode].isEnabled():
            return

        entry_id = None

        if mode != "add":

            entry = self.selected_entry()

            if entry is None:
                return

            entry_id = entry["id"]

        dialog = CareEntryForm(
            self.session,
            self.profile_id,
            self.kind,
            entry_id=entry_id,
            readonly=mode == "details",
            parent=self
        )

        try:

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()

        if self.session.is_unlocked():
            self.reload_entries()

    def change_active(self, active):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        action = "restore" if active else "archive"

        if not self.buttons[action].isEnabled():
            return

        entry = self.selected_entry()

        if entry is None:
            return

        entry_id = entry["id"]

        confirmation = QMessageBox(self)
        confirmation.setWindowTitle("Potwierdzenie")

        confirmation.setText(
            "Czy przywrócić wybrany wpis?"
            if active else
            "Czy przenieść wybrany wpis do archiwum?"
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

        self.session.locked.connect(reject_confirmation)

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

            setter = (
                set_contact_active
                if self.kind == "contact"
                else set_note_active
            )

            if not setter(
                self.profile_id,
                entry_id,
                key,
                active
            ):
                raise ValueError()

            self.reload_entries()

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zmienić stanu wpisu."
                )

    def clear_data(self):

        self._loaded = False
        self.profile_active = False
        self.entries.clear()

        self.table.clearSelection()
        self.table.clearContents()
        self.table.setRowCount(0)

        self.profile_label.clear()
        self.search_input.clear()
        self.status_label.clear()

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
