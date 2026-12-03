
from pathlib import Path
from datetime import date

from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QComboBox,
    QDateEdit,
    QTextEdit,
    QPushButton,
    QFileDialog,
    QMessageBox
)

from PySide6.QtCore import QDate, QLocale, Qt

from modules.document_metadata import DOCUMENT_CATEGORIES
from modules.document_import import import_document


class DocumentAddDialog(QDialog):

    def __init__(self, session, parent=None):

        super().__init__(parent)

        self.session = session
        self.selected_file = None
        self.document_id = None
        self.file_dialog = None

        self.setWindowTitle("Dodaj dokument")
        self.resize(700, 700)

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

        title = QLabel("Dodaj dokument do sejfu")
        title.setObjectName("title")
        layout.addWidget(title)

        layout.addWidget(QLabel("Plik dokumentu"))

        file_layout = QHBoxLayout()

        self.file_input = QLineEdit()
        self.file_input.setReadOnly(True)
        self.file_input.setPlaceholderText(
            "Wybierz PDF, JPG, PNG lub DOCX"
        )

        self.file_button = QPushButton("Wybierz plik")
        self.file_button.clicked.connect(self.choose_file)

        file_layout.addWidget(self.file_input, 1)
        file_layout.addWidget(self.file_button)

        layout.addLayout(file_layout)

        layout.addWidget(QLabel("Nazwa dokumentu"))

        self.name_input = QLineEdit()
        self.name_input.setMaxLength(200)
        self.name_input.setMinimumHeight(42)
        layout.addWidget(self.name_input)

        layout.addWidget(QLabel("Kategoria"))

        self.category_input = QComboBox()
        self.category_input.setMinimumHeight(42)

        for key, label in DOCUMENT_CATEGORIES.items():
            self.category_input.addItem(label, key)

        self.category_input.setCurrentIndex(
            self.category_input.findData("other")
        )

        layout.addWidget(self.category_input)

        layout.addWidget(QLabel("Data dokumentu"))

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("dd.MM.yyyy")
        self.date_input.setLocale(
            QLocale(
                QLocale.Language.Polish,
                QLocale.Country.Poland
            )
        )
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setMaximumDate(QDate.currentDate())
        self.date_input.setMinimumHeight(42)

        layout.addWidget(self.date_input)

        layout.addWidget(QLabel("Opis dokumentu (opcjonalnie)"))

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText(
            "Wprowadź dodatkowe informacje..."
        )
        self.description_input.setMaximumHeight(130)

        layout.addWidget(self.description_input)

        self.status_label = QLabel(
            "Dokument zostanie sprawdzony i zaszyfrowany."
        )
        self.status_label.setWordWrap(True)
        self.status_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        layout.addWidget(self.status_label)

        layout.addStretch()

        buttons = QHBoxLayout()

        self.save_button = QPushButton("Dodaj do sejfu")
        self.save_button.setMinimumHeight(52)
        self.save_button.clicked.connect(self.save_document)

        cancel_button = QPushButton("Anuluj")
        cancel_button.setMinimumHeight(52)
        cancel_button.clicked.connect(self.reject)

        buttons.addWidget(self.save_button)
        buttons.addWidget(cancel_button)

        layout.addLayout(buttons)

        self.session.locked.connect(self.on_locked)
        self.finished.connect(self.cleanup)


    def choose_file(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        chooser = QFileDialog(self)

        chooser.setOption(
            QFileDialog.Option.DontUseNativeDialog, True
        )

        chooser.setWindowTitle("Wybierz dokument")
        chooser.setDirectory(str(Path.home()))

        chooser.setFileMode(
            QFileDialog.FileMode.ExistingFile
        )

        chooser.setNameFilter(
            "Dokumenty (*.pdf *.jpg *.jpeg *.png *.docx)"
        )

        chooser.setLabelText(
            QFileDialog.DialogLabel.Accept, "Wybierz"
        )

        chooser.setLabelText(
            QFileDialog.DialogLabel.Reject, "Anuluj"
        )

        chooser.setLabelText(
            QFileDialog.DialogLabel.FileName, "Nazwa pliku"
        )

        chooser.setLabelText(
            QFileDialog.DialogLabel.LookIn, "Szukaj w"
        )

        self.file_dialog = chooser
        filename = None

        try:

            if chooser.exec() == QDialog.DialogCode.Accepted:

                files = chooser.selectedFiles()

                if files:
                    filename = files[0]

        finally:

            self.file_dialog = None
            chooser.deleteLater()

        self.session.check_timeout()

        if not self.session.is_unlocked():
            return

        if not filename:
            return

        path = Path(filename)

        self.selected_file = filename
        self.file_input.setText(path.name)

        if not self.name_input.text().strip():
            self.name_input.setText(path.stem)


    def save_document(self):

        self.session.check_timeout()

        if not self.session.is_unlocked():
            self.status_label.setText(
                "Sejf jest zablokowany. Zaloguj się ponownie."
            )
            return

        if not self.selected_file:
            self.status_label.setText(
                "Najpierw wybierz plik dokumentu."
            )
            return

        self.save_button.setEnabled(False)
        self.file_button.setEnabled(False)

        try:

            master_key = self.session.get_master_key()

            document_date = self.date_input.date().toString(
                "yyyy-MM-dd"
            )

            self.document_id = import_document(
                filename=self.selected_file,
                master_key=master_key,
                title=self.name_input.text(),
                category=self.category_input.currentData(),
                document_date=document_date,
                description=self.description_input.toPlainText(),
                access_check=self.session.get_master_key
            )

            self.session.check_timeout()

            if not self.session.is_unlocked():
                return

            self.status_label.setText(
                "Dokument został dodany i zaszyfrowany."
            )

            self.accept()

        except Exception as error:

            self.document_id = None

            self.session.check_timeout()

            if not self.session.is_unlocked():
                return

            message = (
                "Nie udało się zaimportować dokumentu. "
                "Sprawdź format, rozmiar i poprawność pliku "
                "oraz dostęp do sejfu."
            )

            self.status_label.setText(message)

        finally:

            active = self.session.is_unlocked()

            self.save_button.setEnabled(active)
            self.file_button.setEnabled(active)


    def clear_fields(self):

        self.selected_file = None

        self.file_input.setText("")
        self.name_input.setText("")
        self.description_input.setPlainText("")

        self.status_label.setText(
            "Dokument zostanie sprawdzony i zaszyfrowany."
        )

        self.category_input.setCurrentIndex(
            self.category_input.findData("other")
        )

        self.date_input.setDate(QDate.currentDate())


    def on_locked(self, reason):

        if self.file_dialog is not None:
            self.file_dialog.reject()

        self.clear_fields()

        self.document_id = None

        self.save_button.setEnabled(False)
        self.file_button.setEnabled(False)

        self.reject()


    def cleanup(self, *args):

        self.clear_fields()

        try:
            self.session.locked.disconnect(
                self.on_locked
            )
        except (RuntimeError, TypeError):
            pass
