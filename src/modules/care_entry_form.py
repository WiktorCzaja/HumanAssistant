from datetime import date

from PySide6.QtCore import Qt, QDate

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QPushButton,
    QLineEdit, QTextEdit, QComboBox,
    QCheckBox, QDateEdit
)

from modules.care_contact import (
    CARE_CONTACT_TYPES, validate_contact
)

from modules.care_note import (
    CARE_NOTE_CATEGORIES, validate_note
)

from modules.care_contact_repository import (
    add_contact, get_contact, update_contact
)

from modules.care_note_repository import (
    add_note, get_note, update_note
)

from modules.care_profile_repository import get_profile


class CareEntryForm(QDialog):

    def __init__(
        self, session, profile_id, kind,
        entry_id=None, readonly=False, parent=None
    ):

        super().__init__(parent)

        if kind not in ("contact", "note"):
            raise ValueError("Nieprawidlowy rodzaj wpisu.")

        self.session = session
        self.profile_id = profile_id
        self.kind = kind
        self.entry_id = entry_id
        self.readonly = readonly
        self._cleaned_up = False
        self._loaded = False
        self.inputs = {}

        contact = kind == "contact"

        title = (
            "Szczegóły" if readonly else
            "Edytuj" if entry_id else "Dodaj"
        )

        title += " kontakt" if contact else " notatkę"

        self.setWindowTitle(title)
        self.resize(850, 750)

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

        form = QFormLayout()
        layout.addLayout(form)

        def line(name, label, limit):

            widget = QLineEdit()
            widget.setMaxLength(limit)

            self.inputs[name] = widget
            form.addRow(label, widget)

        def multiline(name, label):

            widget = QTextEdit()
            widget.setAcceptRichText(False)
            widget.setMinimumHeight(140)

            self.inputs[name] = widget
            form.addRow(label, widget)

        if contact:
            line("name", "Nazwa kontaktu", 200)
        else:
            line("title", "Tytuł", 200)

        self.category_input = QComboBox()

        categories = (
            CARE_CONTACT_TYPES if contact
            else CARE_NOTE_CATEGORIES
        )

        for value, label in categories.items():
            self.category_input.addItem(label, value)

        self.category_input.setCurrentIndex(
            self.category_input.findData(
                "other" if contact else "general"
            )
        )

        form.addRow("Kategoria", self.category_input)

        if contact:

            line("specialization", "Specjalizacja", 200)
            line("institution", "Instytucja", 300)
            line("phone", "Telefon", 100)
            line("email", "E-mail", 254)
            line("address", "Adres", 500)

            multiline("notes", "Uwagi")

        else:

            self.date_input = QDateEdit(
                QDate.currentDate()
            )

            self.date_input.setCalendarPopup(True)
            self.date_input.setDisplayFormat("dd.MM.yyyy")
            self.date_input.setMaximumDate(
                QDate.currentDate()
            )

            form.addRow("Data notatki", self.date_input)

            multiline("content", "Treść notatki")

        self.important_input = QCheckBox(
            "Oznacz jako ważne"
        )

        form.addRow("", self.important_input)

        self.status_label = QLabel()
        self.status_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.status_label.setWordWrap(True)

        layout.addWidget(self.status_label)
        layout.addStretch()

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Zapisz")
        self.back_button = QPushButton("Powrót")

        for button in (
            self.save_button, self.back_button
        ):

            button.setMinimumHeight(55)
            buttons.addWidget(button)

        layout.addLayout(buttons)

        self.save_button.clicked.connect(self.save_entry)
        self.back_button.clicked.connect(self.reject)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)

        self.load_data()
        self.update_controls()

    def load_data(self):

        try:

            key = self.session.get_master_key()

            profile = get_profile(self.profile_id, key)

            if not profile:
                raise ValueError()

            if not profile["active"] and not self.readonly:
                raise ValueError()

            if self.entry_id:

                getter = (
                    get_contact if self.kind == "contact"
                    else get_note
                )

                entry = getter(
                    self.profile_id,
                    self.entry_id,
                    key
                )

                if not entry:
                    raise ValueError()

                if not entry["active"] and not self.readonly:
                    raise ValueError()

                self.session.get_master_key()

                for name, widget in self.inputs.items():

                    if isinstance(widget, QTextEdit):
                        widget.setPlainText(entry[name])
                    else:
                        widget.setText(entry[name])

                self.category_input.setCurrentIndex(
                    self.category_input.findData(
                        entry["category"]
                    )
                )

                self.important_input.setChecked(
                    entry["important"]
                )

                if self.kind == "note":

                    self.date_input.setDate(
                        QDate.fromString(
                            entry["note_date"],
                            Qt.DateFormat.ISODate
                        )
                    )

            self.session.get_master_key()
            self._loaded = True

        except Exception:

            self.clear_fields()

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się odczytać danych."
                )

    def update_controls(self):

        editable = (
            self._loaded
            and not self.readonly
            and not self._cleaned_up
            and self.session.is_unlocked()
        )

        for widget in self.inputs.values():
            widget.setReadOnly(not editable)

        self.category_input.setEnabled(editable)
        self.important_input.setEnabled(editable)

        if self.kind == "note":
            self.date_input.setEnabled(editable)

        self.save_button.setVisible(not self.readonly)
        self.save_button.setEnabled(editable)

    def save_entry(self):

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

            fields = {}

            for name, widget in self.inputs.items():

                fields[name] = (
                    widget.toPlainText()
                    if isinstance(widget, QTextEdit)
                    else widget.text()
                )

            fields["category"] = (
                self.category_input.currentData()
            )

            fields["important"] = (
                self.important_input.isChecked()
            )

            if self.kind == "contact":

                fields = validate_contact(**fields)

                creator = add_contact
                updater = update_contact

            else:

                fields["note_date"] = (
                    self.date_input.date()
                    .toPython().isoformat()
                )

                fields = validate_note(**fields)

                creator = add_note
                updater = update_note

            self.session.get_master_key()

            if self.entry_id:

                fields.pop("active", None)

                if not updater(
                    self.profile_id,
                    self.entry_id,
                    key,
                    **fields
                ):
                    raise ValueError(
                        "Nie znaleziono wpisu."
                    )

            else:

                creator(
                    self.profile_id,
                    key,
                    **fields
                )

            self.accept()

        except ValueError as error:

            if self.session.is_unlocked():
                self.status_label.setText(str(error))

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się zapisać danych."
                )

        finally:

            if not self._cleaned_up:
                self.update_controls()

    def clear_fields(self):

        self._loaded = False

        for widget in self.inputs.values():
            widget.clear()

        self.category_input.setCurrentIndex(0)
        self.important_input.setChecked(False)

        if self.kind == "note":
            self.date_input.setDate(QDate.currentDate())

        self.status_label.clear()
        self.save_button.setEnabled(False)

    def on_locked(self, reason):

        self.clear_fields()
        self.update_controls()
        self.reject()

    def cleanup(self, *args):

        if self._cleaned_up:
            return

        self._cleaned_up = True

        self.clear_fields()
        self.update_controls()

        self.profile_id = None
        self.entry_id = None

        self.session.locked.disconnect(self.on_locked)
