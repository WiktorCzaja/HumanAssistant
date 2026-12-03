
from pathlib import Path
from math import ceil
from datetime import date

from PySide6.QtCore import Qt, QTimer, QDate, QLocale

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QLineEdit,
    QComboBox,
    QMessageBox,
    QDateEdit,
    QTextEdit,
    QFileDialog
)

from modules.document_metadata import DOCUMENT_CATEGORIES
from modules.document_repository import (
    get_documents,
    get_document_metadata,
    update_document,
    delete_document
)

from modules.document_preview_dialog import DocumentPreviewDialog
from modules.document_export import export_document
from modules.document_print import print_document
from modules.document_vault_password import DocumentVaultPasswordDialog
from modules.document_add_dialog import DocumentAddDialog


class DocumentsDialog(QDialog):

    def __init__(self, session, parent=None):

        super().__init__(parent)

        self.session = session
        self.documents = []

        self.setWindowTitle("Moje dokumenty")
        self.resize(1250, 850)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        self.setMinimumSize(320, 240)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        QTimer.singleShot(0, self, lambda: fit_window(self))
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Moje dokumenty")
        title.setObjectName("title")
        layout.addWidget(title)

        session_layout = QHBoxLayout()

        self.session_label = QLabel("Sejf odblokowany")
        self.session_label.setStyleSheet(
            "color: #246b60; font-weight: bold;"
        )

        self.timer_label = QLabel("05:00")

        session_layout.addWidget(self.session_label)
        session_layout.addStretch()
        session_layout.addWidget(
            QLabel("Automatyczna blokada za:")
        )
        session_layout.addWidget(self.timer_label)

        layout.addLayout(session_layout)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Szukaj dokumentu..."
        )
        self.search_input.setMinimumHeight(45)
        self.search_input.setEnabled(False)

        layout.addWidget(self.search_input)

        self.category_input = QComboBox()
        self.category_input.setMinimumHeight(45)

        self.category_input.addItem(
            "Wszystkie kategorie", None
        )

        for category, label in DOCUMENT_CATEGORIES.items():
            self.category_input.addItem(label, category)

        self.category_input.setEnabled(False)

        self.search_input.textChanged.connect(
            self.apply_filters
        )

        self.category_input.currentIndexChanged.connect(
            self.apply_filters
        )

        layout.addWidget(self.category_input)

        self.table = QTableWidget(0, 5)

        self.table.setHorizontalHeaderLabels([
            "Nazwa dokumentu",
            "Kategoria",
            "Data",
            "Format",
            "Rozmiar"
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

        header.setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )

        for column in (2, 3, 4):
            header.setSectionResizeMode(
                column,
                QHeaderView.ResizeMode.ResizeToContents
            )

        self.table.setMinimumHeight(240)
        layout.addWidget(self.table, 1)

        buttons = QGridLayout()
        buttons.setSpacing(10)

        self.action_buttons = {}

        actions = [
            ("add", "Dodaj dokument"),
            ("preview", "Podgląd"),
            ("edit", "Edytuj dane"),
            ("export", "Eksportuj"),
            ("print", "Drukuj"),
            ("delete", "Usuń dokument"),
            ("password", "Zmień hasło"),
            ("lock", "Zablokuj sejf"),
            ("back", "Powrót")
        ]

        for index, (name, label) in enumerate(actions):

            button = QPushButton(label)
            button.setMinimumHeight(55)

            self.action_buttons[name] = button

            buttons.addWidget(
                button,
                index // 3,
                index % 3
            )

            button.setEnabled(
                name in ("lock", "back")
            )

        self.action_buttons["delete"].setStyleSheet(
            "background: #a52532; color: white;"
        )

        self.action_buttons["lock"].clicked.connect(
            self.lock_vault
        )

        self.action_buttons["add"].clicked.connect(
            self.open_add_dialog
        )

        self.action_buttons["back"].clicked.connect(
            self.accept
        )

        self.action_buttons["preview"].clicked.connect(
            self.open_preview_dialog
        )

        self.action_buttons["edit"].clicked.connect(
            self.open_edit_dialog
        )

        self.action_buttons["delete"].clicked.connect(
            self.confirm_delete_document
        )

        self.table.itemSelectionChanged.connect(
            self.update_action_buttons
        )

        self.table.itemDoubleClicked.connect(
            self.open_preview_dialog
        )

        self.action_buttons["export"].clicked.connect(
            self.export_selected_document
        )

        self.action_buttons["print"].clicked.connect(
            self.print_selected_document
        )

        self.action_buttons["password"].clicked.connect(
            self.change_vault_password
        )

        layout.addLayout(buttons)

        self.status_label = QLabel("Liczba dokumentów: 0")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.session.locked.connect(self.on_locked)

        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.update_timer)

        self.finished.connect(self.cleanup)

        self.session.set_activity_root(self)

        self.reload_documents()
        self.update_timer()

        if self.session.is_unlocked():
            self.timer.start()


    @staticmethod
    def format_size(size):

        if size < 1024:
            return f"{size} B"

        if size < 1024 * 1024:
            return f"{size / 1024:.1f} KiB".replace(".", ",")

        return (
            f"{size / (1024 * 1024):.2f} MiB"
            .replace(".", ",")
        )


    def reload_documents(self):

        self.clear_documents()

        try:

            key = self.session.get_master_key()

            documents = get_documents(key)

            self.session.check_timeout()

            if not self.session.is_unlocked():
                self.clear_documents()
                return

            self.documents = documents

            self.action_buttons["add"].setEnabled(True)
            self.action_buttons["password"].setEnabled(True)

            self.search_input.setEnabled(True)
            self.category_input.setEnabled(True)
            self.table.setEnabled(True)

            self.apply_filters()

        except Exception:

            self.clear_documents()

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się odczytać dokumentów."
                )


    def apply_filters(self, *args):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        search = self.search_input.text().strip().casefold()
        category = self.category_input.currentData()

        filtered = []

        for document in self.documents:

            searchable_text = " ".join([
                document.get("title", ""),
                document.get("description", ""),
                document.get("original_filename", "")
            ]).casefold()

            if search and search not in searchable_text:
                continue

            if category and document.get("category") != category:
                continue

            filtered.append(document)

        self.table.setRowCount(len(filtered))

        for row, document in enumerate(filtered):

            values = [
                document["title"],
                DOCUMENT_CATEGORIES.get(
                    document["category"], "Nieznana"
                ),
                date.fromisoformat(
                    document["document_date"]
                ).strftime("%d.%m.%Y"),
                document["extension"].lstrip(".").upper(),
                self.format_size(document["size"])
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(str(value))

                if column == 0:
                    item.setData(
                        Qt.ItemDataRole.UserRole,
                        document["id"]
                    )

                self.table.setItem(row, column, item)

        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)

        self.status_label.setText(
            f"Wyświetlono: {len(filtered)} z "
            f"{len(self.documents)} dokumentów"
        )


    def open_add_dialog(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        dialog = DocumentAddDialog(self.session, self)

        try:

            result = dialog.exec()

            if (
                result == QDialog.DialogCode.Accepted
                and self.session.is_unlocked()
            ):
                self.reload_documents()

        finally:

            dialog.deleteLater()


    def update_action_buttons(self, *args):

        selected = self.selected_document_id() is not None

        for name in ("preview", "edit", "delete", "export", "print"):

            self.action_buttons[name].setEnabled(
                selected and self.session.is_unlocked()
            )


    def open_preview_dialog(self, *args):

        document_id = self.selected_document_id()

        if document_id is None:
            return

        dialog = DocumentPreviewDialog(
            self.session, document_id, self
        )

        try:

            dialog.load_document()

            self.session.check_timeout()

            if self.session.is_unlocked():
                dialog.exec()

        finally:

            dialog.cleanup()
            dialog.deleteLater()


    def open_edit_dialog(self):

        document_id = self.selected_document_id()

        if document_id is None:
            return

        try:

            metadata = get_document_metadata(
                document_id,
                self.session.get_master_key()
            )

            self.session.get_master_key()

            if metadata is None:
                raise ValueError("Brak dokumentu.")

        except Exception:

            if self.session.is_unlocked():
                self.status_label.setText(
                    "Nie udało się odczytać danych dokumentu."
                )

            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Edytuj dane dokumentu")
        dialog.resize(700, 600)

        from PySide6.QtWidgets import QScrollArea, QWidget
        from PySide6.QtCore import QTimer
        from modules.window_manager import fit_window
        dialog.setMinimumSize(320, 240)
        outer = QVBoxLayout(dialog)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea(dialog)
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        layout = QVBoxLayout(body)
        QTimer.singleShot(0, dialog, lambda: fit_window(dialog))

        name = QLineEdit(metadata["title"])
        name.setMaxLength(200)

        category = QComboBox()

        for value, label in DOCUMENT_CATEGORIES.items():
            category.addItem(label, value)

        category.setCurrentIndex(
            category.findData(metadata["category"])
        )

        document_date = QDateEdit()

        document_date.setCalendarPopup(True)
        document_date.setDisplayFormat("dd.MM.yyyy")

        document_date.setLocale(
            QLocale(
                QLocale.Language.Polish,
                QLocale.Country.Poland
            )
        )

        document_date.setDate(
            QDate.fromString(
                metadata["document_date"],
                "yyyy-MM-dd"
            )
        )

        description = QTextEdit()
        description.setPlainText(metadata["description"])

        del metadata

        for label, widget in (
            ("Nazwa dokumentu", name),
            ("Kategoria", category),
            ("Data dokumentu", document_date),
            ("Opis", description)
        ):

            layout.addWidget(QLabel(label))
            layout.addWidget(widget)

        status = QLabel("")
        status.setWordWrap(True)
        layout.addWidget(status)

        buttons = QHBoxLayout()

        save = QPushButton("Zapisz zmiany")
        cancel = QPushButton("Anuluj")

        buttons.addWidget(save)
        buttons.addWidget(cancel)

        layout.addLayout(buttons)

        def clear_fields():

            name.clear()
            description.clear()
            description.document().clearUndoRedoStacks()
            category.setCurrentIndex(0)
            document_date.setDate(QDate.currentDate())
            status.clear()

        def on_locked(reason):

            clear_fields()
            dialog.reject()

        def save_changes():

            try:

                key = self.session.get_master_key()

                updated = update_document(
                    document_id=document_id,
                    master_key=key,
                    title=name.text(),
                    category=category.currentData(),
                    document_date=document_date.date().toString(
                        "yyyy-MM-dd"
                    ),
                    description=description.toPlainText()
                )

                self.session.get_master_key()

                if not updated:
                    raise ValueError("Brak dokumentu.")

                dialog.accept()

            except Exception:

                if self.session.is_unlocked():

                    status.setText(
                        "Nie udało się zapisać zmian. "
                        "Sprawdź wprowadzone dane."
                    )

        save.clicked.connect(save_changes)
        cancel.clicked.connect(dialog.reject)

        self.session.locked.connect(on_locked)

        try:

            self.session.get_master_key()

            result = dialog.exec()

            if (
                result == QDialog.DialogCode.Accepted
                and self.session.is_unlocked()
            ):

                self.reload_documents()

                self.status_label.setText(
                    "Zapisano zmiany dokumentu."
                )

        except ValueError:

            pass

        finally:

            self.session.locked.disconnect(on_locked)
            clear_fields()
            dialog.deleteLater()


    def confirm_delete_document(self):

        document_id = self.selected_document_id()

        if document_id is None:
            return

        dialog = QMessageBox(self)

        dialog.setWindowTitle("Usuń dokument")

        dialog.setIcon(
            QMessageBox.Icon.Warning
        )

        dialog.setText(
            "Czy na pewno chcesz usunąć zaznaczony dokument?"
        )

        dialog.setInformativeText(
            "Dokument zostanie usunięty z sejfu. "
            "Może nadal istnieć w kopiach zapasowych."
        )

        yes = dialog.addButton(
            "Usuń",
            QMessageBox.ButtonRole.YesRole
        )

        no = dialog.addButton(
            "Anuluj",
            QMessageBox.ButtonRole.NoRole
        )

        dialog.setDefaultButton(no)
        dialog.setEscapeButton(no)

        def on_locked(reason):

            dialog.reject()

        self.session.locked.connect(on_locked)

        try:

            self.session.get_master_key()

            dialog.exec()

            if dialog.clickedButton() is not yes:
                return

            key = self.session.get_master_key()

            deleted = delete_document(
                document_id, key
            )

            self.session.get_master_key()

            if deleted:

                self.reload_documents()

                self.status_label.setText(
                    "Dokument został usunięty."
                )

            else:

                self.reload_documents()

                self.status_label.setText(
                    "Dokument już nie istnieje."
                )

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się usunąć dokumentu."
                )

        finally:

            self.session.locked.disconnect(on_locked)
            dialog.deleteLater()


    def confirm_external_operation(self, title, message):

        dialog = QMessageBox(self)
        dialog.setWindowTitle(title)
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setText(message)
        dialog.setIcon(QMessageBox.Icon.Warning)

        yes = dialog.addButton(
            "Kontynuuj",
            QMessageBox.ButtonRole.YesRole
        )

        no = dialog.addButton(
            "Anuluj",
            QMessageBox.ButtonRole.NoRole
        )

        dialog.setDefaultButton(no)
        dialog.setEscapeButton(no)

        def on_locked(reason):
            dialog.reject()

        self.session.locked.connect(on_locked)

        try:

            self.session.get_master_key()
            dialog.exec()
            self.session.get_master_key()

            return dialog.clickedButton() is yes

        except ValueError:

            return False

        finally:

            self.session.locked.disconnect(on_locked)
            dialog.deleteLater()


    def export_selected_document(self):

        document_id = self.selected_document_id()

        if document_id is None:
            return

        if not self.confirm_external_operation(
            "Eksport dokumentu",
            "Eksportowany dokument nie będzie szyfrowany. "
            "Zostanie zapisany poza sejfem. "
            "Może również trafić do kopii zapasowych. "
            "Czy chcesz kontynuować?"
        ):
            return

        dialog = None

        def on_locked(reason):

            if dialog is not None:
                dialog.reject()

        self.session.locked.connect(on_locked)

        try:

            metadata = get_document_metadata(
                document_id,
                self.session.get_master_key()
            )

            if metadata is None:
                raise ValueError("Brak dokumentu.")

            self.session.get_master_key()

            extension = metadata["extension"]

            dialog = QFileDialog(self)

            dialog.setWindowTitle("Eksport dokumentu")

            dialog.setOption(
                QFileDialog.Option.DontUseNativeDialog,
                True
            )

            dialog.setOption(
                QFileDialog.Option.DontConfirmOverwrite,
                True
            )

            dialog.setAcceptMode(
                QFileDialog.AcceptMode.AcceptSave
            )

            dialog.setNameFilter(
                f"Dokument (*{extension})"
            )

            dialog.setDefaultSuffix(
                extension.lstrip(".")
            )

            dialog.setDirectory(str(Path.home()))

            dialog.selectFile(
                metadata["original_filename"]
            )

            del metadata

            dialog.setLabelText(
                QFileDialog.DialogLabel.Accept,
                "Zapisz"
            )

            dialog.setLabelText(
                QFileDialog.DialogLabel.Reject,
                "Anuluj"
            )

            if not dialog.exec():
                return

            self.session.get_master_key()

            files = dialog.selectedFiles()

            if len(files) != 1:
                return

            export_document(
                self.session,
                document_id,
                files[0]
            )

            self.session.get_master_key()

            self.status_label.setText(
                "Dokument został wyeksportowany."
            )

        except FileExistsError:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Plik już istnieje. Wybierz inną nazwę."
                )

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się wyeksportować dokumentu."
                )

        finally:

            self.session.locked.disconnect(on_locked)

            if dialog is not None:
                dialog.deleteLater()


    def print_selected_document(self):

        document_id = self.selected_document_id()

        if document_id is None:
            return

        if not self.confirm_external_operation(
            "Drukowanie dokumentu",
            "Dokument zostanie przekazany poza sejf "
            "do systemu drukowania. "
            "Dane mogą pozostać w kolejce drukarki. "
            "Dokument DOCX będzie drukowany jako tekst. "
            "Czy chcesz kontynuować?"
        ):
            return

        try:

            self.session.get_master_key()

            printed = print_document(
                self.session,
                document_id,
                self
            )

            self.session.get_master_key()

            if printed:

                self.status_label.setText(
                    "Dokument przekazany do drukowania."
                )

        except Exception:

            if self.session.is_unlocked():

                self.status_label.setText(
                    "Nie udało się wydrukować dokumentu."
                )


    def change_vault_password(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        dialog = DocumentVaultPasswordDialog(
            self.session,
            self
        )

        try:

            self.session.get_master_key()

            result = dialog.exec()

            if result == QDialog.DialogCode.Accepted:

                self.session.lock(
                    "Hasło zostało zmienione. "
                    "Odblokuj sejf nowym hasłem."
                )

        finally:

            dialog.cleanup()
            dialog.deleteLater()


    def selected_document_id(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return None

        selected = self.table.selectionModel().selectedRows(0)

        if len(selected) != 1:
            return None

        row = selected[0].row()

        item = self.table.item(row, 0)

        if item is None:
            return None

        return item.data(Qt.ItemDataRole.UserRole)


    def clear_documents(self):

        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        self.table.clearContents()
        self.table.setRowCount(0)

        self.documents.clear()

        self.status_label.setText("Liczba dokumentów: 0")


    def update_timer(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():

            self.on_locked("Sejf jest zablokowany.")
            return

        remaining = ceil(
            self.session.remaining_seconds()
        )

        minutes, seconds = divmod(remaining, 60)

        self.timer_label.setText(
            f"{minutes:02d}:{seconds:02d}"
        )


    def lock_vault(self):

        self.session.lock()


    def on_locked(self, reason):

        self.timer.stop()

        self.clear_documents()

        self.search_input.setText("")
        self.category_input.setCurrentIndex(0)

        self.search_input.setEnabled(False)
        self.category_input.setEnabled(False)
        self.table.setEnabled(False)

        for name, button in self.action_buttons.items():
            button.setEnabled(name == "back")

        self.session_label.setText("Sejf zablokowany")

        self.session_label.setStyleSheet(
            "color: #a52532; font-weight: bold;"
        )

        self.timer_label.setText("00:00")
        self.status_label.setText(reason)


    def cleanup(self, *args):

        self.timer.stop()
        self.session.set_activity_root(None)

        try:
            self.session.locked.disconnect(self.on_locked)
        except (RuntimeError, TypeError):
            pass

        self.clear_documents()
        self.search_input.setText("")

        self.session.lock(
            "Zamknięto moduł dokumentów."
        )
